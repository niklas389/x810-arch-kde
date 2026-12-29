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
 *       and _WRITE; they are its only read and write, and take a raw slot,
 *       key and value.  It has no handler for the numbers its table calls
 *       WEAVER_READ and WEAVER_WRITE: docs/ENCRYPTION-PIN-ANALYSIS.md, 14)
 *     WEAVER_UPDATE            0x2729  only after this run has seen a wait
 *                                      pending (the test "G9")
 * Never: WEAVER_INIT, migration, anything else.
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

#define KV2_GET_APP_INFO 0x2778U
#define KV2_INIT 0x277bU
#define KV2_DEINIT 0x277cU
#define WEAVER_GET_CONFIG 0x2726U
#define WEAVER_UPDATE 0x2729U
#define WEAVER_GET_THROTTLE_TIME 0x2730U
#define WEAVER_READ 0x2766U  /* KV1_ENHANCED_WEAVER_READ in the name table */
#define WEAVER_WRITE 0x2767U /* KV1_ENHANCED_WEAVER_WRITE */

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
    case 0x2778U: /* KV2_GET_APP_INFO */
    case 0x277bU: /* KV2_INIT */
    case 0x277cU: /* KV2_DEINIT */
      return TRUE;
    default:
      return FALSE;
    }
}

/* The two slots of the tests.  They hold random bytes that protect nothing. */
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

/* The command, and for the three of stage 4 what it may be sent with. */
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
              g_print ("  tag %08x value len=%u: %s\n", tag, v,
                       !expect ? "nothing to compare with" :
                       (v == expect_size && !memcmp (out + off, expect, v)) ?
                       "EQUAL to the value written" :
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

static int
usage (void)
{
  g_print ("usage: gts9p-weaver-probe [select | throttle | update |\n"
           "         write SLOT KEYFILE VALUEFILE |\n"
           "         read SLOT KEYFILE [VALUEFILE] |\n"
           "         write-read SLOT KEYFILE VALUEFILE]\n"
           "  SLOT is 14 or 15; the files hold 1 to 32 raw bytes;\n"
           "  read compares the value it gets with VALUEFILE\n");
  return 2;
}

int
main (int argc, char **argv)
{
  const char *mode = argc > 1 ? argv[1] : "config";
  gboolean do_write = !strcmp (mode, "write") || !strcmp (mode, "write-read");
  gboolean do_read = !strcmp (mode, "read") || !strcmp (mode, "write-read");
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
  else if (argc > 2 || (strcmp (mode, "config") && strcmp (mode, "select") &&
                        strcmp (mode, "throttle") && strcmp (mode, "update")))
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
      g_print ("hwvault is not loaded (the fingerprint start has not run): nothing sent\n");
      goto done;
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
  if (do_write)
    ask (vault, WEAVER_WRITE, "WEAVER_WRITE", slot, key, key_size,
         value, value_size, TRUE, 0, 0, 0, 0);
  if (do_read)
    ask (vault, WEAVER_READ, "WEAVER_READ", slot, key, key_size,
         value, value_size, FALSE, 0, 0, 0, 0);
  SIMPLE (WEAVER_GET_THROTTLE_TIME, "WEAVER_GET_THROTTLE_TIME");
  SIMPLE (KV2_DEINIT, "KV2_DEINIT");
  rc = 0;

done:
  if (key)
    secure_clear (key, key_size);
  if (value)
    secure_clear (value, value_size);
  if (error)
    g_print ("setup error: %s\n", error->message);
  return rc;
}
