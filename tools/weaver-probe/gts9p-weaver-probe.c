/* SPDX-License-Identifier: BSD-3-Clause */
/* Read-only questions to the Weaver applet of the K250A secure element of the
 * SM-X810 (Galaxy Tab S9+), through the HwVault trusted app that the
 * fingerprint start has loaded.  docs/ENCRYPTION-PLAN.md, stage 2.
 *
 * It sends ONLY these commands (CLAUDE.md, "Weaver"), and weaver_send() below
 * refuses every other one:
 *     KV2_INIT                 0x277b  the trusted app's session with the element
 *     KV2_GET_APP_INFO         0x2778  only with the argument "select": channel 1,
 *                                      type 0 - selects the Weaver applet and
 *                                      reads its information
 *     WEAVER_GET_CONFIG        0x2726  number of slots, key size, value size
 *     WEAVER_GET_THROTTLE_TIME 0x2730  the longest wait the applet imposes
 *     KV2_DEINIT               0x277c  ends the session
 * No slot is read or written; no key is sent; nothing is stored anywhere.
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
#define WEAVER_GET_THROTTLE_TIME 0x2730U

#define HV_TAG_KV2_CHANNEL 0x01000195U
#define HV_TAG_KV2_TYPE 0x01000196U
#define KV2_CHANNEL_WEAVER 1U
#define HV_TAG_WEAVER_CONFIG 0x020000ceU
#define HV_TAG_WEAVER_TIME_OUT 0x010000caU
#define HV_TAG_LOG 0x02002710U

/* The whole list.  It is also in CLAUDE.md and in check-weaver-commands; the
 * three change together, and only on the owner's word. */
static gboolean
weaver_command_allowed (guint32 command)
{
  switch (command)
    {
    case 0x2726U: /* WEAVER_GET_CONFIG */
    case 0x2730U: /* WEAVER_GET_THROTTLE_TIME */
    case 0x2778U: /* KV2_GET_APP_INFO */
    case 0x277bU: /* KV2_INIT */
    case 0x277cU: /* KV2_DEINIT */
      return TRUE;
    default:
      return FALSE;
    }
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

  if (request_size < 4 || !weaver_command_allowed (get_u32 (request, 0)))
    {
      g_set_error (error, EL721_ERROR, 1,
                   "command 0x%x is not on the Weaver allowlist: not sent",
                   request_size < 4 ? 0U : get_u32 (request, 0));
      return FALSE;
    }
  if (request_size > HWVAULT_WIRE_SIZE)
    {
      g_set_error_literal (error, EL721_ERROR, 1,
                           "request exceeds the shared buffer");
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
  if (transport || result)
    {
      g_set_error (error, EL721_ERROR, result,
                   "command 0x%x failed (transport=%d, result=%u)",
                   get_u32 (request, 0), transport, result);
      return FALSE;
    }
  memcpy (output, response, HWVAULT_WIRE_SIZE);
  return TRUE;
}

/* The answer's items.  The trusted app's own log lines come as items too. */
static void
dump (const char *label, const guint8 *out)
{
  guint32 payload = get_u32 (out, 4);
  gsize end, off = 8;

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
          g_print ("  tag %08x int   = %u (0x%x)\n", tag, v, v);
          if (tag == HV_TAG_WEAVER_TIME_OUT)
            g_print ("    longest wait: %u (unit as the applet gives it)\n", v);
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
              g_print ("  log: %.*s\n", (int) v, (const char *) out + off);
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
}

static gboolean
ask (struct qcomtee_object *vault, guint32 command, const char *name,
     guint32 items, guint32 tag1, guint32 value1, guint32 tag2, guint32 value2)
{
  g_autofree guint8 *req = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autofree guint8 *res = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autoptr (GError) e = NULL;

  put_u32 (req, 0, command);
  put_u32 (req, 4, items * 8);
  if (items > 0)
    {
      put_u32 (req, 8, tag1);
      put_u32 (req, 12, value1);
    }
  if (items > 1)
    {
      put_u32 (req, 16, tag2);
      put_u32 (req, 20, value2);
    }
  if (!weaver_send (vault, req, 8 + items * 8, res, &e))
    {
      g_print ("%s (0x%x): %s\n", name, command, e ? e->message : "send failed");
      return FALSE;
    }
  dump (name, res);
  return TRUE;
}

int
main (int argc, char **argv)
{
  gboolean select = argc > 1 && !strcmp (argv[1], "select");
  g_autoptr (GError) error = NULL;
  El721Qtee *s = g_new0 (El721Qtee, 1);
  qcomtee_result_t result = QCOMTEE_ERROR;
  struct qcomtee_object *vault = QCOMTEE_OBJECT_NULL;
  int rc = 1;

  if (argc > 2 || (argc == 2 && !select))
    {
      g_print ("usage: gts9p-weaver-probe [select]\n");
      return 2;
    }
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
  g_print ("hwvault is loaded\n");

  if (!ask (vault, KV2_INIT, "KV2_INIT", 0, 0, 0, 0, 0))
    goto done;
  if (select)
    ask (vault, KV2_GET_APP_INFO, "KV2_GET_APP_INFO channel=1 type=0", 2,
         HV_TAG_KV2_CHANNEL, KV2_CHANNEL_WEAVER, HV_TAG_KV2_TYPE, 0);
  ask (vault, WEAVER_GET_CONFIG, "WEAVER_GET_CONFIG", 0, 0, 0, 0, 0);
  ask (vault, WEAVER_GET_THROTTLE_TIME, "WEAVER_GET_THROTTLE_TIME", 0, 0, 0, 0, 0);
  ask (vault, KV2_DEINIT, "KV2_DEINIT", 0, 0, 0, 0, 0);
  rc = 0;

done:
  if (error)
    g_print ("setup error: %s\n", error->message);
  return rc;
}
