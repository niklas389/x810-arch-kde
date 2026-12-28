/* SPDX-License-Identifier: MIT */
/*
 * gts9p_speaker.so: the speaker processing (speaker-dsp.c) as a LADSPA
 * plugin, one channel per instance, for PipeWire's filter-chain.  The
 * control ports are the fields of struct sb_params in their order; the
 * output port "latency" says by how many samples the output is late.
 * At another rate than 48 kHz the plugin passes its input on unchanged.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <ladspa.h>

#include "speaker-dsp.h"

#define CONTROLS (sizeof(struct sb_params) / sizeof(float))
enum { PORT_IN, PORT_OUT, PORT_LATENCY, PORT_CONTROL };
#define PORTS (PORT_CONTROL + CONTROLS)

struct plugin {
	struct sb *sb;
	int bypass;
	struct sb_params now;
	LADSPA_Data *port[PORTS];
};

static LADSPA_Handle instantiate(const LADSPA_Descriptor *d, unsigned long rate)
{
	struct plugin *p = calloc(1, sizeof(*p));

	(void)d;
	if (!p)
		return NULL;
	p->bypass = rate != SB_RATE;
	p->sb = sb_new();
	if (!p->sb) {
		free(p);
		return NULL;
	}
	return p;
}

static void connect_port(LADSPA_Handle h, unsigned long port, LADSPA_Data *data)
{
	struct plugin *p = h;

	if (port < PORTS)
		p->port[port] = data;
}

static void activate(LADSPA_Handle h)
{
	struct plugin *p = h;

	sb_reset(p->sb);
}

static void run(LADSPA_Handle h, unsigned long n)
{
	struct plugin *p = h;
	struct sb_params wanted;
	float *values = (float *)&wanted;
	unsigned long i;

	if (p->port[PORT_LATENCY])
		*p->port[PORT_LATENCY] = p->bypass ? 0 : sb_latency();
	if (!p->port[PORT_IN] || !p->port[PORT_OUT])
		return;
	if (p->bypass) {
		if (p->port[PORT_IN] != p->port[PORT_OUT])
			memmove(p->port[PORT_OUT], p->port[PORT_IN], n * sizeof(LADSPA_Data));
		return;
	}
	for (i = 0; i < CONTROLS; i++)
		values[i] = p->port[PORT_CONTROL + i] ? *p->port[PORT_CONTROL + i] : 0;
	if (memcmp(&wanted, &p->now, sizeof(wanted))) {
		p->now = wanted;
		sb_configure(p->sb, &p->now);
	}
	sb_process(p->sb, p->port[PORT_IN], p->port[PORT_OUT], n);
}

static void cleanup(LADSPA_Handle h)
{
	struct plugin *p = h;

	sb_free(p->sb);
	free(p);
}

static LADSPA_PortDescriptor kinds[PORTS];
static LADSPA_PortRangeHint hints[PORTS];
static char names[PORTS][24];
static const char *name_list[PORTS];
static LADSPA_Descriptor descriptor;

static unsigned series(unsigned at, const char *stem, unsigned count)
{
	unsigned i;

	for (i = 1; i <= count; i++)
		snprintf(names[at++], sizeof(names[0]), "%s%u", stem, i);
	return at;
}

static unsigned single(unsigned at, const char *name)
{
	snprintf(names[at], sizeof(names[0]), "%s", name);
	return at + 1;
}

__attribute__((constructor))
static void describe(void)
{
	unsigned at = PORT_CONTROL, i;

	strcpy(names[PORT_IN], "In");
	strcpy(names[PORT_OUT], "Out");
	strcpy(names[PORT_LATENCY], "latency");
	/* The order of struct sb_params. */
	at = single(at, "pre_gain");
	at = single(at, "pre_knee");
	at = series(at, "eq_freq", SB_EQ);
	at = series(at, "eq_width", SB_EQ);
	at = series(at, "eq_gain", SB_EQ);
	at = single(at, "highpass");
	at = single(at, "multiband");
	at = series(at, "gain", SB_LIST);
	at = series(at, "target", SB_LIST);
	at = series(at, "attack", SB_LIST);
	at = series(at, "release", SB_LIST);
	at = single(at, "ceiling");
	at = single(at, "level");
	at = single(at, "level_gain");
	at = single(at, "level_target");
	at = single(at, "level_attack");
	at = single(at, "level_release");
	if (at != PORTS)
		abort();
	for (i = 0; i < PORTS; i++) {
		name_list[i] = names[i];
		kinds[i] = LADSPA_PORT_INPUT | LADSPA_PORT_CONTROL;
		hints[i].HintDescriptor = LADSPA_HINT_DEFAULT_0;	/* a control left out is 0 */
	}
	kinds[PORT_IN] = LADSPA_PORT_INPUT | LADSPA_PORT_AUDIO;
	kinds[PORT_OUT] = LADSPA_PORT_OUTPUT | LADSPA_PORT_AUDIO;
	kinds[PORT_LATENCY] = LADSPA_PORT_OUTPUT | LADSPA_PORT_CONTROL;

	descriptor.UniqueID = 0;
	descriptor.Label = "gts9p_speaker";
	descriptor.Properties = LADSPA_PROPERTY_HARD_RT_CAPABLE;
	descriptor.Name = "Galaxy Tab S9+ speaker processing";
	descriptor.Maker = "x810-arch-kde";
	descriptor.Copyright = "MIT";
	descriptor.PortCount = PORTS;
	descriptor.PortDescriptors = kinds;
	descriptor.PortNames = name_list;
	descriptor.PortRangeHints = hints;
	descriptor.instantiate = instantiate;
	descriptor.connect_port = connect_port;
	descriptor.activate = activate;
	descriptor.run = run;
	descriptor.cleanup = cleanup;
}

__attribute__((visibility("default")))
const LADSPA_Descriptor *ladspa_descriptor(unsigned long index)
{
	return index == 0 ? &descriptor : NULL;
}
