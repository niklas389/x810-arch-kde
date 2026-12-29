/* SPDX-License-Identifier: BSD-3-Clause */
/* Read-only One UI 9 HwVault / K250A probe for the SM-X810 (Galaxy Tab S9+).
 *
 * Purpose: prove, before anything is enrolled or any credential is touched,
 * that on One UI 9 the HwVault trusted app can reach and power the K250A secure
 * element from inside TrustZone (qsee_i2c_open(10)), so libfprint no longer
 * needs /dev/k250a.  See ../ONEUI9-HWVAULT-FINDINGS.md.
 *
 * It loads/looks up the hwvault TA and sends ONLY these read commands:
 *     KV2_INIT       0x277b   bring up the TA's I2C/GRDG stack (idempotent)
 *     KV2_TEST_I2C   0x2774   probe the SE bus
 *     KV2_GET_INFO   0x2775   firmware/hardware/bootloader versions
 *     KV2_DEINIT     0x277c   end the TA's session with the SE; only with the
 *                             argument "deinit" (at the end) or "reinit"
 *                             (then KV2_INIT and KV2_GET_INFO once more)
 *     KV1_GET_RAMDON 0x2760   one CREATE_NONCE (32 bytes)
 * With the argument "weaver-info" it sends instead, and nothing else:
 *     KV2_INIT, KV2_GET_INFO,
 *     KV2_GET_APP_INFO 0x2778 with channel 1 and type 0: the trusted app
 *                             selects the element's Weaver applet and asks it
 *                             for its information (256 bytes), a read
 *                             (docs/ENCRYPTION-PIN-ANALYSIS.md, section 11),
 *     KV2_DEINIT.
 * It NEVER sends a write/provision/lock/delete/factory-reset/firmware-update
 * command.  Nothing is enrolled; nothing is written to the secure element.
 *
 * Build: see build.sh (mirrors the gts9p-fingerprint secure-owner build; needs
 * the gts9p-qtee-static SDK and the kernel spcom uapi header).  This program is
 * for manual, authorised use on the owner's own tablet.
 */
#define _GNU_SOURCE
#include "el721-qtee.c"

#define KV2_TEST_I2C 0x2774U
#define KV2_GET_INFO 0x2775U
#define KV2_GET_APP_INFO 0x2778U
#define KV2_DEINIT 0x277cU
#define HV_TAG_KV2_CHANNEL 0x01000195U
#define HV_TAG_KV2_TYPE 0x01000196U
/* Channel 1 is the Weaver applet's; 0 would reach the credential applet. */
#define KV2_CHANNEL_WEAVER 1U

static void
dump_tlv (const char *label, const guint8 *out)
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
        }
      else if ((tag >> 24) == 2)
        {
          if (v > end - off)
            {
              g_print ("  tag %08x bytes len=%u (overruns, stop)\n", tag, v);
              break;
            }
          g_print ("  tag %08x bytes len=%u:", tag, v);
          for (guint32 i = 0; i < v && i < 512; i++)
            g_print (" %02x", out[off + i]);
          g_print (v > 512 ? " ...\n" : "\n");
          /* The TA answers some commands with a line of its own log. */
          g_print ("    text: ");
          for (guint32 i = 0; i < v && i < 512; i++)
            g_print ("%c", g_ascii_isprint (out[off + i]) ? out[off + i] : '.');
          g_print ("\n");
          off += v;
        }
      else
        {
          g_print ("  tag %08x unknown type, stop\n", tag);
          break;
        }
    }
}

static void
send_simple (struct qcomtee_object *vault, guint32 cmd, const char *name)
{
  g_autofree guint8 *req = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autofree guint8 *res = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autoptr (GError) e = NULL;

  put_u32 (req, 0, cmd);
  put_u32 (req, 4, 0);
  if (!hwvault_send (vault, req, 8, res, &e))
    {
      g_print ("%s (0x%x): send failed: %s\n", name, cmd,
               e ? e->message : "unknown");
      return;
    }
  dump_tlv (name, res);
}

/* KV2_GET_APP_INFO for the Weaver applet: two integer items, as Samsung's
 * client builds them.  An answer with status 0 and an item 0x02000191 of 256
 * bytes: the applet answered.  Status 0 and no item: it could not be selected. */
static void
send_weaver_app_info (struct qcomtee_object *vault, guint32 type)
{
  g_autofree guint8 *req = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autofree guint8 *res = g_malloc0 (HWVAULT_WIRE_SIZE);
  g_autoptr (GError) e = NULL;

  put_u32 (req, 0, KV2_GET_APP_INFO);
  put_u32 (req, 4, 16);
  put_u32 (req, 8, HV_TAG_KV2_CHANNEL);
  put_u32 (req, 12, KV2_CHANNEL_WEAVER);
  put_u32 (req, 16, HV_TAG_KV2_TYPE);
  put_u32 (req, 20, type);
  if (!hwvault_send (vault, req, 24, res, &e))
    {
      g_print ("KV2_GET_APP_INFO (0x%x): send failed: %s\n", KV2_GET_APP_INFO,
               e ? e->message : "unknown");
      return;
    }
  dump_tlv ("KV2_GET_APP_INFO channel=1 type=0", res);
}

int
main (int argc, char **argv)
{
  const char *mode = argc > 1 ? argv[1] : "";
  g_autoptr (GError) error = NULL;
  El721Qtee *s = g_new0 (El721Qtee, 1);
  qcomtee_result_t result = QCOMTEE_ERROR;
  struct qcomtee_object *vault = QCOMTEE_OBJECT_NULL;
  int rc = 1;

  s->firmware_directory = g_strdup (el721_qtee_firmware_directory ());
  s->root = open_root (&error);
  if (!s->root)
    goto done;
  s->client_env = open_client_env (s->root, &error);
  if (!s->client_env)
    goto done;
  s->app_loader = open_service (s->client_env, QSEECOM_APP_LOADER_UID, &error);
  if (!s->app_loader)
    goto done;
  /* The interrupt listener is the secure owner's while that runs (the device
   * opens once); it is needed to load the trusted app, not to talk to one
   * that is loaded.  "weaver-info" only talks to a loaded one. */
  if (strcmp (mode, "weaver-info") && !register_qis_listener (s, &error))
    goto done;

  if (!lookup_ta (s, "hwvault", &vault, &result))
    {
      g_print ("hwvault lookup transport failed\n");
      goto done;
    }
  if ((result || vault == QCOMTEE_OBJECT_NULL) && !strcmp (mode, "weaver-info"))
    {
      g_print ("hwvault is not loaded (the fingerprint start has not run): nothing sent\n");
      goto done;
    }
  if (result || vault == QCOMTEE_OBJECT_NULL)
    {
      qcomtee_object_refs_dec (vault);
      vault = QCOMTEE_OBJECT_NULL;
      if (!load_ta (s, s->firmware_directory, "hwvault", &vault, &error))
        {
          g_print ("hwvault load failed: %s\n",
                   error ? error->message : "unknown");
          goto done;
        }
      g_print ("hwvault loaded from %s\n", s->firmware_directory);
    }
  else
    {
      g_print ("hwvault already resident\n");
    }
  s->hwvault = vault;

  if (!strcmp (mode, "weaver-info"))
    {
      send_simple (vault, HWVAULT_CMD_KV2_INIT, "KV2_INIT");
      send_simple (vault, KV2_GET_INFO, "KV2_GET_INFO");
      send_weaver_app_info (vault, 0);
      send_simple (vault, KV2_DEINIT, "KV2_DEINIT");
      rc = 0;
      goto done;
    }

  /* --- read-only probes --- */
  /* The same KV2_INIT hwvault_kv2_init() sends, with its answer shown. */
  send_simple (vault, HWVAULT_CMD_KV2_INIT, "KV2_INIT");
  send_simple (vault, KV2_TEST_I2C, "KV2_TEST_I2C");
  send_simple (vault, KV2_GET_INFO, "KV2_GET_INFO");
  /* The request hwvault_get_nonce() sends, with the whole answer shown. */
  send_simple (vault, HWVAULT_CMD_KV1_GET_RAMDON, "KV1_GET_RAMDON");
  if (!strcmp (mode, "reinit"))
    {
      send_simple (vault, KV2_DEINIT, "KV2_DEINIT");
      send_simple (vault, HWVAULT_CMD_KV2_INIT, "KV2_INIT (again)");
      send_simple (vault, KV2_GET_INFO, "KV2_GET_INFO (again)");
    }
  if (!strcmp (mode, "deinit") || !strcmp (mode, "reinit"))
    send_simple (vault, KV2_DEINIT, "KV2_DEINIT");
  rc = 0;

done:
  if (error)
    g_print ("setup error: %s\n", error->message);
  return rc;
}
