// SPDX-License-Identifier: GPL-2.0-only
/*
 * Power for the K250A secure element of the Galaxy Tab S9 family, and
 * nothing else.
 *
 * With One UI 8/9 firmware TrustZone owns the element's I2C bus and pins and
 * talks to it itself, but the 1.8 V rail (PM8550VS-G LDO2, Samsung's
 * pm_v6g_l2) is still switched by the kernel: stock One UI 9 keeps a
 * "sec_k250a_platform_misc" device with that supply for exactly this.
 *
 * The rail is on while this module is loaded.  The RPMh sequence is the one
 * of sec_k250a.c in kat1ewolf/fedora-galaxy-tab-s9-plus; the rail has no
 * consumer node in the device tree because Samsung's bootloader rejects a
 * tree that grows.  This file must never touch the bus, its pins or the
 * reset line: on this firmware that resets the tablet.
 */
#include <linux/delay.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>

#include <soc/qcom/cmd-db.h>
#include <soc/qcom/rpmh.h>
#include <soc/qcom/tcs.h>

#define K250A_VOLTAGE_MV	1800
#define RPMH_REGULATOR_MODE_HPM	7
#define RPMH_VRM_VOLTAGE	0x0
#define RPMH_VRM_ENABLE		0x4
#define RPMH_VRM_MODE		0x8

static struct platform_device *rpmh_pdev;
static u32 ldo_addr;

static int __init k250a_power_init(void)
{
	struct tcs_cmd on[] = {
		{ .addr = RPMH_VRM_VOLTAGE, .data = K250A_VOLTAGE_MV },
		{ .addr = RPMH_VRM_MODE, .data = RPMH_REGULATOR_MODE_HPM },
		{ .addr = RPMH_VRM_ENABLE, .data = 1 },
	};
	struct device_node *np;
	const char *pmic_id;
	int i, ret;

	if (!of_machine_is_compatible("samsung,gts9uwifi") &&
	    !of_machine_is_compatible("samsung,gts9pwifi"))
		return -ENODEV;

	for_each_compatible_node(np, NULL, "qcom,pm8550vs-rpmh-regulators") {
		if (!of_property_read_string(np, "qcom,pmic-id", &pmic_id) &&
		    !strcmp(pmic_id, "g")) {
			rpmh_pdev = of_find_device_by_node(np);
			of_node_put(np);
			break;
		}
	}
	if (!rpmh_pdev)
		return -ENODEV;

	ldo_addr = cmd_db_read_addr("ldog2");
	if (!ldo_addr) {
		ret = -ENODEV;
		goto put;
	}
	for (i = 0; i < ARRAY_SIZE(on); i++)
		on[i].addr += ldo_addr;

	ret = rpmh_write(&rpmh_pdev->dev, RPMH_ACTIVE_ONLY_STATE, on,
			 ARRAY_SIZE(on));
	if (ret)
		goto put;
	msleep(20);
	pr_info("gts9p_k250a_power: PM8550VS-G LDO2 (%#x) on at %d mV\n",
		ldo_addr, K250A_VOLTAGE_MV);
	return 0;

put:
	put_device(&rpmh_pdev->dev);
	return ret;
}

static void __exit k250a_power_exit(void)
{
	struct tcs_cmd off = { .addr = ldo_addr + RPMH_VRM_ENABLE, .data = 0 };

	if (rpmh_write(&rpmh_pdev->dev, RPMH_ACTIVE_ONLY_STATE, &off, 1))
		pr_err("gts9p_k250a_power: switching the rail off failed\n");
	put_device(&rpmh_pdev->dev);
}

module_init(k250a_power_init);
module_exit(k250a_power_exit);
MODULE_DESCRIPTION("Galaxy Tab S9 K250A secure element supply rail");
MODULE_LICENSE("GPL");
