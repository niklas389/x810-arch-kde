/* SPDX-License-Identifier: BSD-3-Clause */
/* Questions to the Weaver applet of the K250A secure element of the SM-X810
 * (Galaxy Tab S9+), through the HwVault trusted app that the fingerprint start
 * has loaded.  docs/ENCRYPTION-PLAN.md, stages 2 and 4.
 *
 * It sends ONLY these commands (CLAUDE.md, "Weaver"), and weaver_send() below
 * refuses every other one:
 *   read-only
 *     KV2_INIT                 0x277b  the trusted app's session with the element
 *     KV2_GET_APP_INFO         0x2778  only with the argument "select": channel 1,
 *                                      type 0 - selects the Weaver applet and
 *                                      reads its information
 *     WEAVER_GET_CONFIG        0x2726  number of slots, key size, value size
 *     WEAVER_GET_THROTTLE_TIME 0x2730  the wait pending now
 *     KV2_DEINIT               0x277c  ends the session
 *   the slot tests of stage 4 (owner, 2026-12-29)
 *     write                    0x2767  slots 15 and 14 only
 *     read                     0x2766  slots 15 and 14 only; a wrong key is a
 *                                      guess that the element counts
 *       (the trusted app's name table calls the two KV1_ENHANCED_WEAVER_READ
 *       and _WRITE; they are its only read and write.  It has no handler
 *       for the numbers its table calls WEAVER_READ and WEAVER_WRITE.)
 *     WEAVER_UPDATE            0x2729  only after this run has seen a wait
 *                                      pending (the test "G9")
 *     SET_MIGRATION_DATA       0x2769  (owner, 2026-12-29) only to seed the
 *                                      state 1 for slot 15 or 14: one item of
 *                                      16 state bytes, all others zero.  The
 *                                      trusted app refuses read and write
 *                                      for a slot without a state; with
 *                                      state 1 the next write also stores a
 *                                      record (number 8) in the element's
 *                                      credential store, which the owner
 *                                      has accepted
 *                                      (docs/ENCRYPTION-PIN-BUILD.md, 5)
 * Never: WEAVER_INIT, the migration command 0x2768, anything else.
 *
 * Slot 14 is for tests.  Slot 15 is the boot PIN's (owner, 2026-12-30): the
 * mode "serve" is the early boot's dialogue with the element
 * (packages/gts9p-early-boot/init).  It sends the same commands, prints
 * neither the key nor the value, and none of the trusted app's log.
 *
 * The fingerprint driver's own sender (hwvault_send() in el721-qtee.c) keeps
 * its own allowlist, which has no Weaver command, and is not used here: this
 * file comes with its own sender and its own check (check-weaver-commands).
 * el721-qtee.c is included for the connection to the trusted app only.
 *
 * The element takes one KV2_INIT per power-on: switch its rail off and on
 * before a run, and keep fprintd from starting meanwhile (README.md).
 */
#define _GNU_SOURCE
#include "el721-qtee.c"
#include <fcntl.h>
#include <poll.h>
#include <stdarg.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>

#define KV2_GET_APP_INFO 0x2778U
#define KV2_INIT 0x277bU
#define KV2_DEINIT 0x277cU
#define WEAVER_GET_CONFIG 0x2726U
#define WEAVER_UPDATE 0x2729U
#define WEAVER_GET_THROTTLE_TIME 0x2730U
#define WEAVER_READ 0x2766U  /* KV1_ENHANCED_WEAVER_READ in the name table */
#define WEAVER_WRITE 0x2767U /* KV1_ENHANCED_WEAVER_WRITE */
#define WEAVER_SET_MIGRATION_DATA 0x2769U

#define HV_TAG_KV2_CHANNEL 0x01000195U
#define HV_TAG_KV2_TYPE 0x01000196U
#define KV2_CHANNEL_WEAVER 1U
#define HV_TAG_WEAVER_KEY 0x020000c8U
#define HV_TAG_WEAVER_VALUE 0x020000c9U
#define HV_TAG_WEAVER_TIME_OUT 0x010000caU
#define HV_TAG_WEAVER_CB 0x010000cbU /* result or count of failures: to be seen */
#define HV_TAG_WEAVER_SLOT_ID 0x010000ccU
#define HV_TAG_WEAVER_CD 0x010000cdU /* the other of the two */
#define HV_TAG_WEAVER_CONFIG 0x020000ceU
#define HV_TAG_WEAVER_STATES 0x020000cfU /* one state byte for each slot */
#define WEAVER_STATES_SIZE 16U
#define WEAVER_STATE_SEED 1U /* the only state this tool may set */
#define HV_TAG_STATUS 0x01000001U
#define WEAVER_MAX 32U
#define HV_TAG_LOG 0x02002710U

/* The whole list.  It is also in CLAUDE.md and in check-weaver-commands; the
 * three change together, and only on the owner's word. */
static gboolean
weaver_command_allowed (guint32 command)
{
  switch (command)
    {
    case 0x2726U: /* WEAVER_GET_CONFIG */
    case 0x2729U: /* WEAVER_UPDATE, only with a wait pending */
    case 0x2730U: /* WEAVER_GET_THROTTLE_TIME */
    case 0x2766U: /* read, slots below only */
    case 0x2767U: /* write, slots below only */
    case 0x2769U: /* SET_MIGRATION_DATA, state 1 for one slot below only */
    case 0x2778U: /* KV2_GET_APP_INFO */
    case 0x277bU: /* KV2_INIT */
    case 0x277cU: /* KV2_DEINIT */
      return TRUE;
    default:
      return FALSE;
    }
}

/* The two slots of the rule (CLAUDE.md, "Weaver"): 14 for tests, with random
 * bytes that protect nothing; 15 the boot PIN's since 2026-12-30. */
static gboolean
weaver_slot_allowed (guint32 slot)
{
  switch (slot)
    {
    case 14U:
    case 15U:
      return TRUE;
    default:
      return FALSE;
    }
}

/* Set by weaver_send() alone, when an answer of this run carried a wait that
 * is not zero. */
static gboolean wait_pending;

/* The command, and for the four of stage 4 what it may be sent with. */
static gboolean
weaver_request_allowed (const guint8 *request, gsize request_size)
{
  guint32 command;
  gsize off = 8;
  guint slots = 0;

  if (request_size < 8 || request_size > HWVAULT_WIRE_SIZE)
    return FALSE;
  command = get_u32 (request, 0);
  if (!weaver_command_allowed (command))
    return FALSE;
  if (get_u32 (request, 4) != request_size - 8)
    return FALSE;
  switch (command)
    {
    case WEAVER_READ:
    case WEAVER_WRITE:
      /* exactly one slot item, and it names an allowed slot */
      while (off + 8 <= request_size)
        {
          guint32 tag = get_u32 (request, off);
          guint32 v = get_u32 (request, off + 4);

          off += 8;
          if ((tag >> 24) == 1)
            {
              if (tag == HV_TAG_WEAVER_SLOT_ID)
                {
                  if (!weaver_slot_allowed (v))
                    return FALSE;
                  slots++;
                }
            }
          else if ((tag >> 24) == 2 && v <= request_size - off)
            off += v;
          else
            return FALSE;
        }
      return off == request_size && slots == 1;
    case WEAVER_UPDATE:
      return request_size == 8 && wait_pending;
    case WEAVER_SET_MIGRATION_DATA:
      /* one item, the 16 state bytes: all zero but the byte of one allowed
       * slot, and that one the seed state */
      if (request_size != 8 + 8 + WEAVER_STATES_SIZE ||
          get_u32 (request, 8) != HV_TAG_WEAVER_STATES ||
          get_u32 (request, 12) != WEAVER_STATES_SIZE)
        return FALSE;
      for (guint32 i = 0; i < WEAVER_STATES_SIZE; i++)
        {
          if (!request[16 + i])
            continue;
          if (request[16 + i] != WEAVER_STATE_SEED || !weaver_slot_allowed (i))
            return FALSE;
          slots++;
        }
      return slots == 1;
    default:
      return TRUE;
    }
}

/* Does this answer carry a wait that is not zero? */
static gboolean
answer_has_wait (const guint8 *out)
{
  guint32 payload = get_u32 (out, 4);
  gsize end, off = 8;

  if (payload > HWVAULT_WIRE_SIZE - 8)
    return FALSE;
  end = 8 + payload;
  while (off + 8 <= end)
    {
      guint32 tag = get_u32 (out, off);
      guint32 v = get_u32 (out, off + 4);

      off += 8;
      if ((tag >> 24) == 1)
        {
          if (tag == HV_TAG_WEAVER_TIME_OUT && v != 0)
            return TRUE;
        }
      else if ((tag >> 24) == 2 && v <= end - off)
        off += v;
      else
        break;
    }
  return FALSE;
}

/* As hwvault_send() of the driver, with this file's allowlist. */
static gboolean
weaver_send (struct qcomtee_object *vault, const guint8 *request,
             gsize request_size, guint8 *output, GError **error)
{
  g_autofree guint8 *input = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autofree guint8 *response = g_malloc0 (HWVAULT_WIRE_SIZE);
  guint32 is_64_bit = 1;
  struct qcomtee_param params[10] = { 0 };
  qcomtee_result_t result = QCOMTEE_ERROR;
  int transport;
  guint i;

  if (!weaver_request_allowed (request, request_size))
    {
      g_set_error (error, EL721_ERROR, 1,
                   "command 0x%x is not allowed by the Weaver rule as asked "
                   "(the list, slots 14 and 15, update only with a wait "
                   "pending): not sent",
                   request_size < 4 ? 0U : get_u32 (request, 0));
      return FALSE;
    }
  memcpy (input, request, request_size);
  params[0] = (struct qcomtee_param) {
    .attr = QCOMTEE_UBUF_INPUT, .ubuf = { input, HWVAULT_WIRE_SIZE } };
  params[1] = (struct qcomtee_param) {
    .attr = QCOMTEE_UBUF_INPUT, .ubuf = { response, HWVAULT_WIRE_SIZE } };
  params[2] = (struct qcomtee_param) {
    .attr = QCOMTEE_UBUF_INPUT, .ubuf = { NULL, 0 } };
  params[3] = (struct qcomtee_param) {
    .attr = QCOMTEE_UBUF_INPUT, .ubuf = { &is_64_bit, sizeof (is_64_bit) } };
  params[4] = (struct qcomtee_param) {
    .attr = QCOMTEE_UBUF_OUTPUT, .ubuf = { input, HWVAULT_WIRE_SIZE } };
  params[5] = (struct qcomtee_param) {
    .attr = QCOMTEE_UBUF_OUTPUT, .ubuf = { response, HWVAULT_WIRE_SIZE } };
  for (i = 6; i < G_N_ELEMENTS (params); i++)
    params[i] = (struct qcomtee_param) {
      .attr = QCOMTEE_OBJREF_INPUT, .object = QCOMTEE_OBJECT_NULL };
  transport = qcomtee_object_invoke (vault, QSEECOM_SEND_REQUEST_OP,
                                     params, G_N_ELEMENTS (params), &result);
  secure_clear (input, HWVAULT_WIRE_SIZE);
  if (transport || result)
    {
      g_set_error (error, EL721_ERROR, result,
                   "command 0x%x failed (transport=%d, result=%u)",
                   get_u32 (request, 0), transport, result);
      secure_clear (response, HWVAULT_WIRE_SIZE);
      return FALSE;
    }
  memcpy (output, response, HWVAULT_WIRE_SIZE);
  secure_clear (response, HWVAULT_WIRE_SIZE);
  if (answer_has_wait (output))
    wait_pending = TRUE;
  return TRUE;
}

/* What dump() saw in the last answer: main() decides by it whether the next
 * step of a test is taken. */
static gboolean last_has_status;
static guint32 last_status;
static guint last_to_element;
static gboolean last_value_equal;
static gboolean last_has_wait;
static guint32 last_wait;
static gboolean last_has_result;
static guint32 last_result;   /* 0 right key, 2 wrong key, 3 throttled */
static guint32 last_failures; /* the element's count of wrong keys */

/* "serve" has dump() keep the value of a read, until it is written out. */
static gboolean keep_value;
static guint8 kept_value[WEAVER_MAX];
static gsize kept_value_size;

/* "wait": how long one session is kept open, and how often it asks.  The
 * element starts a wait over with every new session (seen on the tablet:
 * 810000 again after 333 s of it had been served), so a wait has to be
 * served in one session: WEAVER_WAIT_SECONDS in the environment raises the
 * limit for a long one. */
#define WAIT_DEFAULT_SECONDS 330U
#define WAIT_LIMIT_SECONDS 7200U
#define WAIT_STEP_SECONDS 5U

/* The answer's items.  The trusted app's own log lines come as items too;
 * the ones about messages to the element are counted, since a read may be
 * answered from the trusted app's memory without asking the element. */
static void
dump (const char *label, const guint8 *out, const guint8 *expect,
      gsize expect_size)
{
  guint32 payload = get_u32 (out, 4);
  gsize end, off = 8;
  guint to_element = 0;

  last_has_status = FALSE;
  last_status = 0;
  last_to_element = 0;
  last_value_equal = FALSE;
  last_has_wait = FALSE;
  last_wait = 0;
  last_has_result = FALSE;
  last_result = 0;
  last_failures = 0;
  if (payload > HWVAULT_WIRE_SIZE - 8)
    {
      g_print ("%s: implausible payload length %u\n", label, payload);
      return;
    }
  end = 8 + payload;
  g_print ("%s: status-word=0x%x payload=%u bytes\n", label, get_u32 (out, 0),
           payload);
  while (off + 8 <= end)
    {
      guint32 tag = get_u32 (out, off);
      guint32 v = get_u32 (out, off + 4);

      off += 8;
      if ((tag >> 24) == 1)
        {
          const char *name = tag == HV_TAG_STATUS ? "status" :
                             tag == HV_TAG_WEAVER_TIME_OUT ? "wait" :
                             tag == HV_TAG_WEAVER_CB ? "cb (result or failures)" :
                             tag == HV_TAG_WEAVER_CD ? "cd (failures or result)" :
                             "";
          g_print ("  tag %08x int   = %u (0x%x) %s\n", tag, v, v, name);
          if (tag == HV_TAG_STATUS)
            {
              last_has_status = TRUE;
              last_status = v;
            }
          if (tag == HV_TAG_WEAVER_TIME_OUT)
            {
              last_has_wait = TRUE;
              last_wait = v;
            }
          if (tag == HV_TAG_WEAVER_CD)
            {
              last_has_result = TRUE;
              last_result = v;
            }
          if (tag == HV_TAG_WEAVER_CB)
            last_failures = v;
        }
      else if ((tag >> 24) == 2)
        {
          if (v > end - off)
            {
              g_print ("  tag %08x bytes len=%u (overruns, stop)\n", tag, v);
              break;
            }
          if (tag == HV_TAG_LOG)
            {
              if (memmem (out + off, v, "star_dev_write", 14))
                to_element++;
              g_print ("  log: %.*s\n", (int) v, (const char *) out + off);
            }
          else if (tag == HV_TAG_WEAVER_VALUE)
            {
              /* the value itself is not printed */
              last_value_equal = expect && v == expect_size &&
                                 !memcmp (out + off, expect, v);
              if (keep_value && v >= 1 && v <= WEAVER_MAX)
                {
                  memcpy (kept_value, out + off, v);
                  kept_value_size = v;
                }
              g_print ("  tag %08x value len=%u: %s\n", tag, v,
                       !expect ? "nothing to compare with" :
                       last_value_equal ? "EQUAL to the value written" :
                       "DIFFERENT from the value written");
            }
          else
            {
              g_print ("  tag %08x bytes len=%u:", tag, v);
              for (guint32 i = 0; i < v && i < 32; i++)
                g_print (" %02x", out[off + i]);
              g_print (v > 32 ? " ...\n" : "\n");
              if (tag == HV_TAG_WEAVER_CONFIG && v == 3)
                g_print ("    slots=%u key_size=%u value_size=%u\n",
                         out[off], out[off + 1], out[off + 2]);
            }
          off += v;
        }
      else
        {
          g_print ("  tag %08x unknown type, stop\n", tag);
          break;
        }
    }
  g_print ("  messages to the element in this answer's log: %u\n", to_element);
  last_to_element = to_element;
}

static gsize
add_int (guint8 *req, gsize size, guint32 tag, guint32 value)
{
  put_u32 (req, size, tag);
  put_u32 (req, size + 4, value);
  return size + 8;
}

static gsize
add_bytes (guint8 *req, gsize size, guint32 tag, const guint8 *data, gsize n)
{
  put_u32 (req, size, tag);
  put_u32 (req, size + 4, (guint32) n);
  memcpy (req + size + 8, data, n);
  return size + 8 + n;
}

/* One command.  slot < 0: no slot item; key, value: NULL for none. */
static gboolean
ask (struct qcomtee_object *vault, guint32 command, const char *name,
     int slot, const guint8 *key, gsize key_size,
     const guint8 *value, gsize value_size, gboolean send_value,
     guint32 tag1, guint32 value1, guint32 tag2, guint32 value2)
{
  g_autofree guint8 *req = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autofree guint8 *res = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autoptr (GError) e = NULL;
  gsize size = 8;
  gboolean ok;

  put_u32 (req, 0, command);
  if (tag1)
    size = add_int (req, size, tag1, value1);
  if (tag2)
    size = add_int (req, size, tag2, value2);
  if (slot >= 0)
    size = add_int (req, size, HV_TAG_WEAVER_SLOT_ID, (guint32) slot);
  if (key)
    size = add_bytes (req, size, HV_TAG_WEAVER_KEY, key, key_size);
  if (value && send_value)
    size = add_bytes (req, size, HV_TAG_WEAVER_VALUE, value, value_size);
  put_u32 (req, 4, (guint32) (size - 8));
  ok = weaver_send (vault, req, size, res, &e);
  secure_clear (req, HWVAULT_WIRE_SIZE);
  if (!ok)
    {
      g_print ("%s (0x%x): %s\n", name, command, e ? e->message : "send failed");
      return FALSE;
    }
  dump (name, res, value, value_size);
  secure_clear (res, HWVAULT_WIRE_SIZE);
  return TRUE;
}

#define SIMPLE(command, name) \
  ask (vault, command, name, -1, NULL, 0, NULL, 0, FALSE, 0, 0, 0, 0)

/* Give one slot the state 1 in the trusted app's memory; the other 15 state
 * bytes are sent as zero, which is what they are while nothing has set them. */
static gboolean
seed (struct qcomtee_object *vault, int slot)
{
  g_autofree guint8 *req = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autofree guint8 *res = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autoptr (GError) e = NULL;
  guint8 states[WEAVER_STATES_SIZE] = { 0 };
  gsize size = 8;

  if (slot < 0 || slot >= (int) WEAVER_STATES_SIZE)
    return FALSE;
  states[slot] = WEAVER_STATE_SEED;
  put_u32 (req, 0, WEAVER_SET_MIGRATION_DATA);
  size = add_bytes (req, size, HV_TAG_WEAVER_STATES, states, sizeof (states));
  put_u32 (req, 4, (guint32) (size - 8));
  if (!weaver_send (vault, req, size, res, &e))
    {
      g_print ("SET_MIGRATION_DATA (0x%x): %s\n", WEAVER_SET_MIGRATION_DATA,
               e ? e->message : "send failed");
      return FALSE;
    }
  dump ("SET_MIGRATION_DATA", res, NULL, 0);
  return TRUE;
}

static gboolean
load (const char *path, guint8 **data, gsize *size)
{
  g_autoptr (GError) e = NULL;

  if (!g_file_get_contents (path, (gchar **) data, size, &e))
    {
      g_print ("%s: %s\n", path, e->message);
      return FALSE;
    }
  if (*size < 1 || *size > WEAVER_MAX)
    {
      g_print ("%s: %" G_GSIZE_FORMAT " bytes, need 1 to %u\n", path, *size,
               WEAVER_MAX);
      return FALSE;
    }
  return TRUE;
}

/* ---- "serve": the early boot's dialogue ----
 *
 * One session with the element for as long as the tablet asks for its PIN,
 * because the element counts a wait down only inside a session and starts
 * it over with a new one (seen on the tablet).  The other side writes one
 * key to a line of standard input, as hexadecimal digits, and reads lines
 * from standard output:
 *
 *   wait SECONDS        a wait is pending; said again every few seconds
 *   ready               the next key is read now
 *   open                the key was right: the value is in OUTFILE; the end
 *   wrong COUNT SECONDS the key was wrong; the element's count and its wait
 *   throttled COUNT SECONDS  the element's other refusal, with its wait
 *   error WORD          setup, init, wait, key (a line that is no key; no
 *                       read was sent for it), read, result, file
 *
 * After "wrong", "throttled" and "error key" it goes on with the wait, if
 * there is one, and "ready".  The other errors end it, and so does the
 * line "quit" or the end of the input; during a wait any input ends it,
 * and what it holds is not looked at.  A read is never sent while the
 * element reports a wait.  Nothing else is written to standard output, and
 * neither the key nor the value to anything but the request and OUTFILE. */

static void
print_nothing (const gchar *text)
{
  (void) text;
}

static void tell (const char *format, ...) G_GNUC_PRINTF (1, 2);

static void
tell (const char *format, ...)
{
  va_list arguments;

  va_start (arguments, format);
  vdprintf (STDOUT_FILENO, format, arguments);
  va_end (arguments);
}

/* The bytes of a line of hexadecimal digits, or -1 if it is no key. */
static gssize
parse_key (const char *line, guint8 *key)
{
  gsize n = strlen (line);

  if (!n || line[n - 1] != '\n')
    return -1;
  n--;
  if (n < 2 || n > 2 * WEAVER_MAX || n % 2)
    return -1;
  for (gsize i = 0; i < n; i += 2)
    {
      int high = g_ascii_xdigit_value (line[i]);
      int low = g_ascii_xdigit_value (line[i + 1]);

      if (high < 0 || low < 0)
        return -1;
      key[i / 2] = (guint8) (high << 4 | low);
    }
  return (gssize) (n / 2);
}

enum serve_verdict { SERVE_OPEN, SERVE_WRONG, SERVE_THROTTLED, SERVE_ERROR };

/* What the answer to a read, as dump() left it, means. */
static enum serve_verdict
read_verdict (void)
{
  if (!last_has_result)
    return SERVE_ERROR;
  if (last_result == 0)
    return last_has_status && !last_status && kept_value_size ? SERVE_OPEN :
                                                                 SERVE_ERROR;
  if (last_result == 2)
    return SERVE_WRONG;
  if (last_result == 3)
    return SERVE_THROTTLED;
  return SERVE_ERROR;
}

static guint
wait_seconds (guint32 milliseconds)
{
  return milliseconds / 1000U + (milliseconds % 1000U ? 1U : 0U);
}

/* Asks for the pending wait until it is 0, and says it while it is not.
 * 1: no wait is left.  0: the element does not say, or WAIT_LIMIT_SECONDS
 * have passed.  -1: the other side wrote something, or closed its end. */
static int
serve_wait (struct qcomtee_object *vault)
{
  gint64 start = g_get_monotonic_time ();

  for (;;)
    {
      struct pollfd input = { .fd = STDIN_FILENO, .events = POLLIN };

      if (!SIMPLE (WEAVER_GET_THROTTLE_TIME, "WEAVER_GET_THROTTLE_TIME") ||
          !last_has_wait || !last_has_status || last_status)
        return 0;
      if (!last_wait)
        return 1;
      if ((g_get_monotonic_time () - start) / G_USEC_PER_SEC >=
          (gint64) WAIT_LIMIT_SECONDS)
        return 0;
      tell ("wait %u\n", wait_seconds (last_wait));
      if (poll (&input, 1, (int) (WAIT_STEP_SECONDS * 1000U)) > 0)
        return -1;
    }
}

static int
serve (struct qcomtee_object *vault, int slot, int out)
{
  char line[2 * WEAVER_MAX + 16];
  guint8 key[WEAVER_MAX];
  int rc = 7;

  keep_value = TRUE;
  for (;;)
    {
      gssize n;
      gboolean sent;
      int waited = serve_wait (vault);

      if (waited < 0)
        {
          rc = 9;
          break;
        }
      if (!waited)
        {
          tell ("error wait\n");
          break;
        }
      tell ("ready\n");
      if (!fgets (line, sizeof line, stdin) || !strcmp (line, "quit\n"))
        {
          rc = 9;
          break;
        }
      n = parse_key (line, key);
      if (n < 0)
        {
          /* the rest of a line that is too long is no key either */
          while (!strchr (line, '\n') && fgets (line, sizeof line, stdin))
            ;
          secure_clear (line, sizeof line);
          secure_clear (key, sizeof key);
          tell ("error key\n");
          continue;
        }
      secure_clear (line, sizeof line);
      /* asked once more right before the read: never one during a wait */
      waited = serve_wait (vault);
      if (waited <= 0)
        {
          secure_clear (key, sizeof key);
          if (waited < 0)
            rc = 9;
          else
            tell ("error wait\n");
          break;
        }
      kept_value_size = 0;
      sent = ask (vault, WEAVER_READ, "WEAVER_READ", slot, key, (gsize) n,
                  NULL, 0, FALSE, 0, 0, 0, 0);
      secure_clear (key, sizeof key);
      if (!sent)
        {
          tell ("error read\n");
          break;
        }
      switch (read_verdict ())
        {
        case SERVE_OPEN:
          if (write (out, kept_value, kept_value_size) !=
              (gssize) kept_value_size)
            {
              tell ("error file\n");
              goto end;
            }
          tell ("open\n");
          rc = 0;
          goto end;
        case SERVE_WRONG:
          tell ("wrong %u %u\n", last_failures, wait_seconds (last_wait));
          break;
        case SERVE_THROTTLED:
          tell ("throttled %u %u\n", last_failures, wait_seconds (last_wait));
          break;
        default:
          tell ("error result\n");
          goto end;
        }
    }
end:
  secure_clear (kept_value, sizeof kept_value);
  kept_value_size = 0;
  keep_value = FALSE;
  return rc;
}

static int
usage (void)
{
  g_print ("usage: gts9p-weaver-probe [select | throttle | update |\n"
           "         write SLOT KEYFILE VALUEFILE |\n"
           "         read SLOT KEYFILE [VALUEFILE] |\n"
           "         write-read SLOT KEYFILE VALUEFILE |\n"
           "         seed-write-read SLOT KEYFILE VALUEFILE |\n"
           "         seed-read SLOT KEYFILE [VALUEFILE] |\n"
           "         wait | wait-read SLOT KEYFILE [VALUEFILE] |\n"
           "         serve SLOT OUTFILE]\n"
           "  SLOT is 14 or 15; the files hold 1 to 32 raw bytes;\n"
           "  read compares the value it gets with VALUEFILE;\n"
           "  seed-write-read first serves a pending wait in its session (and\n"
           "  sends nothing more if it is not over in time), then sets the\n"
           "  slot's state to 1, goes on to the write only if that was\n"
           "  answered with status 0 and without a message to the element,\n"
           "  and to the read only if the write was answered with status 0;\n"
           "  seed-read sets the slot's state to 1 and reads (for tests: a\n"
           "  slot whose state another slot's write has taken);\n"
           "  wait keeps one session open and asks for the pending wait every\n"
           "  few seconds until it is 0 (the read-only query, nothing else);\n"
           "  wait-read then reads, and does not read if the wait is not 0;\n"
           "  serve keeps one session open, takes keys as lines of\n"
           "  hexadecimal digits on standard input, answers each on standard\n"
           "  output and writes the value of a right one to OUTFILE, which\n"
           "  must not exist\n");
  return 2;
}

int
main (int argc, char **argv)
{
  const char *mode = argc > 1 ? argv[1] : "config";
  gboolean do_set = !strcmp (mode, "seed-write-read");
  gboolean do_seed = do_set || !strcmp (mode, "seed-read");
  gboolean do_write = !strcmp (mode, "write") || !strcmp (mode, "write-read") ||
                      do_set;
  /* A new value is not written into a pending wait: the wait is served
   * first, in this session, as wait-read serves it. */
  gboolean do_wait = !strcmp (mode, "wait") || !strcmp (mode, "wait-read") ||
                     do_set;
  gboolean do_read = !strcmp (mode, "read") || !strcmp (mode, "write-read") ||
                     !strcmp (mode, "wait-read") || do_seed;
  gboolean do_serve = !strcmp (mode, "serve");
  int out = -1;
  g_autoptr (GError) error = NULL;
  El721Qtee *s = g_new0 (El721Qtee, 1);
  qcomtee_result_t result = QCOMTEE_ERROR;
  struct qcomtee_object *vault = QCOMTEE_OBJECT_NULL;
  g_autofree guint8 *key = NULL;
  g_autofree guint8 *value = NULL;
  gsize key_size = 0, value_size = 0;
  int slot = -1;
  int rc = 1;

  if (do_write || do_read)
    {
      if (argc < 4 || argc > 5 || (do_write && argc != 5))
        return usage ();
      slot = !strcmp (argv[2], "14") ? 14 : !strcmp (argv[2], "15") ? 15 : -1;
      if (slot < 0)
        return usage ();
      if (!load (argv[3], &key, &key_size) ||
          (argc == 5 && !load (argv[4], &value, &value_size)))
        return 2;
    }
  else if (do_serve)
    {
      if (argc != 4)
        return usage ();
      slot = !strcmp (argv[2], "14") ? 14 : !strcmp (argv[2], "15") ? 15 : -1;
      if (slot < 0)
        return usage ();
      g_set_print_handler (print_nothing);
      out = open (argv[3], O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC,
                  S_IRUSR | S_IWUSR);
      if (out < 0)
        {
          tell ("error file\n");
          return 7;
        }
    }
  else if (argc > 2 || (strcmp (mode, "config") && strcmp (mode, "select") &&
                        strcmp (mode, "throttle") && strcmp (mode, "update") &&
                        strcmp (mode, "wait")))
    return usage ();

  s->root = open_root (&error);
  if (!s->root)
    goto done;
  s->client_env = open_client_env (s->root, &error);
  if (!s->client_env)
    goto done;
  s->app_loader = open_service (s->client_env, QSEECOM_APP_LOADER_UID, &error);
  if (!s->app_loader)
    goto done;
  if (!lookup_ta (s, "hwvault", &vault, &result))
    {
      g_print ("hwvault lookup transport failed\n");
      goto done;
    }
  if (result || vault == QCOMTEE_OBJECT_NULL)
    {
      /* Stage 5: the trusted app without the fingerprint start around it,
       * as an early boot would have it.  Only when asked to, with the
       * directory of the tablet's own signed files; loading is the app
       * loader's business (load_ta() of el721-qtee.c) and sends the trusted
       * app nothing.  It is unloaded when this program ends (seen on the
       * tablet: the next run had to load it again). */
      const char *directory = g_getenv ("WEAVER_HWVAULT_DIR");

      if (!directory || !*directory)
        {
          g_print ("hwvault is not loaded (the fingerprint start has not run): nothing sent\n");
          goto done;
        }
      vault = QCOMTEE_OBJECT_NULL;
      if (!load_ta (s, directory, "hwvault", &vault, &error) ||
          vault == QCOMTEE_OBJECT_NULL)
        {
          g_print ("hwvault could not be loaded from %s: nothing sent\n", directory);
          goto done;
        }
      g_print ("hwvault was not loaded: loaded here from %s\n", directory);
    }
  g_print ("hwvault is loaded; mode %s%s%s\n", mode, slot >= 0 ? ", slot " : "",
           slot >= 0 ? argv[2] : "");

  if (!SIMPLE (KV2_INIT, "KV2_INIT"))
    goto done;
  if (!strcmp (mode, "select"))
    ask (vault, KV2_GET_APP_INFO, "KV2_GET_APP_INFO channel=1 type=0", -1,
         NULL, 0, NULL, 0, FALSE,
         HV_TAG_KV2_CHANNEL, KV2_CHANNEL_WEAVER, HV_TAG_KV2_TYPE, 0);
  if (!strcmp (mode, "select") || !strcmp (mode, "config"))
    SIMPLE (WEAVER_GET_CONFIG, "WEAVER_GET_CONFIG");
  if (!strcmp (mode, "update"))
    {
      SIMPLE (WEAVER_GET_THROTTLE_TIME, "WEAVER_GET_THROTTLE_TIME before");
      /* weaver_send() refuses this unless the answer above carried a wait */
      SIMPLE (WEAVER_UPDATE, "WEAVER_UPDATE");
    }
  rc = 0;
  if (do_serve)
    {
      if (!last_has_status || last_status)
        {
          tell ("error init\n");
          rc = 7;
        }
      else
        rc = serve (vault, slot, out);
    }
  if (do_wait)
    {
      gint64 start = g_get_monotonic_time ();
      const char *asked = g_getenv ("WEAVER_WAIT_SECONDS");
      guint64 limit = asked ? g_ascii_strtoull (asked, NULL, 10) : 0;
      gboolean over = FALSE;

      if (limit < 1 || limit > WAIT_LIMIT_SECONDS)
        limit = WAIT_DEFAULT_SECONDS;
      g_print ("WAIT: one session for at most %u s\n", (guint) limit);

      for (;;)
        {
          guint seconds;

          if (!SIMPLE (WEAVER_GET_THROTTLE_TIME, "WEAVER_GET_THROTTLE_TIME"))
            break;
          seconds = (guint) ((g_get_monotonic_time () - start) / G_USEC_PER_SEC);
          g_print ("WAIT: after %u s the wait is %u%s\n", seconds, last_wait,
                   last_has_wait ? "" : " (no wait item in the answer)");
          if (last_has_wait && !last_wait && last_has_status && !last_status)
            {
              over = TRUE;
              break;
            }
          if (seconds >= limit)
            break;
          g_usleep (WAIT_STEP_SECONDS * G_USEC_PER_SEC);
        }
      if (!over)
        {
          g_print ("STOP: the wait is not over%s\n",
                   do_set ? "; no seed, no write, no read" :
                   do_read ? "; no read" : "");
          do_seed = do_write = do_read = FALSE;
          rc = 6;
        }
    }
  if (do_seed)
    {
      if (!seed (vault, slot) || !last_has_status || last_status ||
          last_to_element)
        {
          g_print ("STOP: the seed was not answered with status 0 and no "
                   "message to the element; no write, no read\n");
          do_write = do_read = FALSE;
          rc = 3;
        }
    }
  if (do_write)
    {
      gboolean sent = ask (vault, WEAVER_WRITE, "WEAVER_WRITE", slot, key,
                           key_size, value, value_size, TRUE, 0, 0, 0, 0);

      if (do_set && (!sent || !last_has_status || last_status))
        {
          g_print ("STOP: the write was not answered with status 0; "
                   "no read\n");
          do_read = FALSE;
          rc = 4;
        }
    }
  if (do_read)
    {
      ask (vault, WEAVER_READ, "WEAVER_READ", slot, key, key_size,
           value, value_size, FALSE, 0, 0, 0, 0);
      if (do_set)
        {
          g_print ("RESULT: the value read is %s\n",
                   last_value_equal ? "the value written" :
                   "NOT the value written");
          if (!last_value_equal)
            rc = 5;
        }
    }
  SIMPLE (WEAVER_GET_THROTTLE_TIME, "WEAVER_GET_THROTTLE_TIME");
  SIMPLE (KV2_DEINIT, "KV2_DEINIT");

done:
  if (do_serve)
    {
      if (rc == 1)
        tell ("error setup\n");
      if (close (out))
        rc = rc ? rc : 7;
      if (rc)
        unlink (argv[3]);
    }
  if (key)
    secure_clear (key, key_size);
  if (value)
    secure_clear (value, value_size);
  if (error)
    g_print ("setup error: %s\n", error->message);
  return rc;
}
