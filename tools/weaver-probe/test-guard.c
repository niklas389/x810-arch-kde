/* SPDX-License-Identifier: BSD-3-Clause */
/* What weaver_request_allowed() lets through, tried without a trusted app:
 * build.sh runs this before it links the tool.  Nothing is sent from here. */
#define main weaver_probe_main
#include "gts9p-weaver-probe.c"
#undef main

static guint failures;

static void
expect (const char *what, guint32 a, guint32 b, gboolean got, gboolean want)
{
  if (got == want)
    return;
  failures++;
  g_print ("test-guard: %s (0x%x, %u): %s, expected %s\n", what, a, b,
           got ? "allowed" : "refused", want ? "allowed" : "refused");
}

static gsize
slot_request (guint8 *req, guint32 command, guint32 slot, gboolean value)
{
  static const guint8 bytes[WEAVER_MAX] = { 1 };
  gsize size = 8;

  put_u32 (req, 0, command);
  size = add_int (req, size, HV_TAG_WEAVER_SLOT_ID, slot);
  size = add_bytes (req, size, HV_TAG_WEAVER_KEY, bytes, sizeof (bytes));
  if (value)
    size = add_bytes (req, size, HV_TAG_WEAVER_VALUE, bytes, sizeof (bytes));
  put_u32 (req, 4, (guint32) (size - 8));
  return size;
}

static gsize
seed_request (guint8 *req, guint32 tag, const guint8 *states, gsize n)
{
  gsize size = 8;

  put_u32 (req, 0, WEAVER_SET_MIGRATION_DATA);
  size = add_bytes (req, size, tag, states, n);
  put_u32 (req, 4, (guint32) (size - 8));
  return size;
}

int
main (void)
{
  g_autofree guint8 *req = g_malloc0 (HWVAULT_WIRE_SIZE);
  static const guint32 slots[] = { 0, 1, 13, 16, 17, 255, 256 + 15, 0x8000000fU,
                                   0xffffffffU };
  gsize size;
  guint32 c, i;

  /* every command of the range, with nothing after it */
  for (i = 0; i < 0x100; i++)
    {
      c = (0x27U << 8) | i;
      put_u32 (req, 0, c);
      put_u32 (req, 4, 0);
      expect ("bare command", c, 0, weaver_request_allowed (req, 8),
              c == WEAVER_GET_CONFIG || c == WEAVER_GET_THROTTLE_TIME ||
              c == KV2_GET_APP_INFO || c == KV2_INIT || c == KV2_DEINIT);
    }
  for (c = WEAVER_READ; c <= WEAVER_WRITE; c++)
    {
      gboolean value = c == WEAVER_WRITE;

      for (i = 14; i <= 15; i++)
        {
          size = slot_request (req, c, i, value);
          expect ("slot", c, i, weaver_request_allowed (req, size), TRUE);
          /* a length that does not fit the request */
          expect ("short", c, i, weaver_request_allowed (req, size - 1), FALSE);
          put_u32 (req, 4, (guint32) (size - 4));
          expect ("length", c, i, weaver_request_allowed (req, size), FALSE);
          /* a second slot item, allowed or not */
          size = slot_request (req, c, i, value);
          size = add_int (req, size, HV_TAG_WEAVER_SLOT_ID, 3);
          put_u32 (req, 4, (guint32) (size - 8));
          expect ("two slots", c, i, weaver_request_allowed (req, size), FALSE);
          size = slot_request (req, c, i, value);
          size = add_int (req, size, HV_TAG_WEAVER_SLOT_ID, i);
          put_u32 (req, 4, (guint32) (size - 8));
          expect ("slot twice", c, i, weaver_request_allowed (req, size), FALSE);
          /* a bytes item that runs past the end */
          size = slot_request (req, c, i, value);
          put_u32 (req, 20, 4096);
          expect ("overrun", c, i, weaver_request_allowed (req, size), FALSE);
        }
      for (i = 0; i < G_N_ELEMENTS (slots); i++)
        {
          size = slot_request (req, c, slots[i], value);
          expect ("other slot", c, slots[i], weaver_request_allowed (req, size),
                  FALSE);
        }
    }

  /* an answer with and without a wait */
  memset (req, 0, 64);
  put_u32 (req, 4, 16);
  put_u32 (req, 8, HV_TAG_WEAVER_TIME_OUT);
  put_u32 (req, 12, 0);
  put_u32 (req, 16, HV_TAG_STATUS);
  expect ("answer, wait 0", 0, 0, answer_has_wait (req), FALSE);
  put_u32 (req, 12, 30000);
  expect ("answer, wait 30000", 0, 0, answer_has_wait (req), TRUE);

  /* update: refused without a wait (seen above); with one, only bare */
  wait_pending = TRUE;
  put_u32 (req, 0, WEAVER_UPDATE);
  put_u32 (req, 4, 0);
  expect ("update with a wait", WEAVER_UPDATE, 0,
          weaver_request_allowed (req, 8), TRUE);
  size = slot_request (req, WEAVER_UPDATE, 15, FALSE);
  expect ("update with items", WEAVER_UPDATE, 15,
          weaver_request_allowed (req, size), FALSE);

  /* SET_MIGRATION_DATA: bare it is refused (seen above); allowed only as
   * one item of 16 bytes, all zero but a 1 for slot 14 or 15 */
  for (i = 0; i < WEAVER_STATES_SIZE; i++)
    for (c = 0; c < 256; c++)
      {
        guint8 states[WEAVER_STATES_SIZE] = { 0 };

        states[i] = (guint8) c;
        size = seed_request (req, HV_TAG_WEAVER_STATES, states, sizeof (states));
        expect ("seed, slot and state", i, c, weaver_request_allowed (req, size),
                (i == 14 || i == 15) && c == 1);
      }
  {
    guint8 states[WEAVER_STATES_SIZE + 1] = { 0 };

    states[14] = states[15] = 1;
    size = seed_request (req, HV_TAG_WEAVER_STATES, states, WEAVER_STATES_SIZE);
    expect ("seed, two slots", 14, 15, weaver_request_allowed (req, size), FALSE);
    states[14] = 0;
    states[3] = 1;
    size = seed_request (req, HV_TAG_WEAVER_STATES, states, WEAVER_STATES_SIZE);
    expect ("seed, another slot too", 3, 15, weaver_request_allowed (req, size),
            FALSE);
    states[3] = 0;
    size = seed_request (req, HV_TAG_WEAVER_STATES, states, WEAVER_STATES_SIZE);
    expect ("seed, slot 15", 15, 1, weaver_request_allowed (req, size), TRUE);
    /* other lengths, another tag, more items, a length that does not fit */
    expect ("seed, short", 15, 1, weaver_request_allowed (req, size - 1), FALSE);
    size = seed_request (req, HV_TAG_WEAVER_STATES, states, WEAVER_STATES_SIZE - 1);
    expect ("seed, 15 bytes", 15, 1, weaver_request_allowed (req, size), FALSE);
    size = seed_request (req, HV_TAG_WEAVER_STATES, states, WEAVER_STATES_SIZE + 1);
    expect ("seed, 17 bytes", 15, 1, weaver_request_allowed (req, size), FALSE);
    size = seed_request (req, HV_TAG_WEAVER_VALUE, states, WEAVER_STATES_SIZE);
    expect ("seed, another tag", 15, 1, weaver_request_allowed (req, size), FALSE);
    size = seed_request (req, HV_TAG_WEAVER_STATES, states, WEAVER_STATES_SIZE);
    size = add_int (req, size, HV_TAG_WEAVER_SLOT_ID, 15);
    put_u32 (req, 4, (guint32) (size - 8));
    expect ("seed, a slot item too", 15, 1, weaver_request_allowed (req, size),
            FALSE);
    size = seed_request (req, HV_TAG_WEAVER_STATES, states, WEAVER_STATES_SIZE);
    size = add_bytes (req, size, HV_TAG_WEAVER_STATES, states, WEAVER_STATES_SIZE);
    put_u32 (req, 4, (guint32) (size - 8));
    expect ("seed, two items", 15, 1, weaver_request_allowed (req, size), FALSE);
    size = seed_request (req, HV_TAG_WEAVER_STATES, states, WEAVER_STATES_SIZE);
    put_u32 (req, 4, (guint32) (size - 4));
    expect ("seed, length", 15, 1, weaver_request_allowed (req, size), FALSE);
    /* the migration command itself stays refused, with anything */
    size = seed_request (req, HV_TAG_WEAVER_STATES, states, WEAVER_STATES_SIZE);
    put_u32 (req, 0, WEAVER_SET_MIGRATION_DATA - 1);
    expect ("migration", WEAVER_SET_MIGRATION_DATA - 1, 15,
            weaver_request_allowed (req, size), FALSE);
  }

  if (failures)
    {
      g_print ("test-guard: %u wrong\n", failures);
      return 1;
    }
  g_print ("test-guard: the guard lets through what the rule allows, nothing else\n");
  return 0;
}
