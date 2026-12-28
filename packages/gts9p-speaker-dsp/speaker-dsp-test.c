/* SPDX-License-Identifier: MIT */
/*
 * Tests of speaker-dsp.c with made-up tunings, and a way to run a tuning
 * over a file:
 *
 *   speaker-dsp-test                          the tests
 *   speaker-dsp-test PARAMS IN OUT [CHUNK]    PARAMS: the fields of struct
 *       sb_params as text, in their order; IN, OUT: raw 32-bit float
 *       samples of one channel; CHUNK: samples per call
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "speaker-dsp.h"

#define PI 3.14159265358979323846
static int failures;

#define CHECK(what, ok) do { \
	if (!(ok)) { failures++; printf("FAILED: %s (line %d)\n", what, __LINE__); } \
} while (0)

static int near(double a, double b, double by) { return fabs(a - b) <= by; }

/* A tuning that changes nothing but for the bass split's ripple. */
static struct sb_params plain(void)
{
	struct sb_params p;
	int i;

	memset(&p, 0, sizeof(p));
	p.pre_knee = 7;
	p.multiband = 1;
	for (i = 0; i < SB_LIST; i++) {
		p.attack[i] = 10;
		p.release[i] = 100;
	}
	return p;
}

static double db(double x) { return 20 * log10(x); }

/* The peak of the last quarter of n samples of a sine through the chain. */
static double sine_out(const struct sb_params *p, double freq, double peak_db, int n)
{
	struct sb *sb = sb_new();
	float *x = malloc(n * sizeof(float));
	double top = 0, amp = pow(10, peak_db / 20);
	int i;

	for (i = 0; i < n; i++)
		x[i] = amp * sin(2 * PI * freq * i / SB_RATE);
	sb_configure(sb, p);
	sb_process(sb, x, x, n);
	for (i = n - n / 4; i < n; i++)
		if (fabs(x[i]) > top)
			top = fabs(x[i]);
	free(x);
	sb_free(sb);
	return db(top);
}

static void test_curves(void)
{
	static const double x[3] = { -96, -10, 6 }, y[3] = { -96, -10, -10 };
	double c[5];

	/* make-up 3, target -12: -47 at -50, then steps of 8.75 where they
	 * stay under the make-up line */
	sb_band_curve(3, -12, 0, c);
	CHECK("band curve", near(c[0], -93, 1e-9) && near(c[1], -47, 1e-9) && near(c[2], -32, 1e-9)
	      && near(c[3], -20.75, 1e-9) && near(c[4], -12, 1e-9));
	sb_band_curve(3, -12, 1, c);
	CHECK("band curve in whole dB", near(c[3], -20, 1e-9));
	sb_band_curve(0, 0, 0, c);
	CHECK("no gain, no target: a straight line",
	      near(c[1], -50, 1e-9) && near(c[2], -35, 1e-9) && near(c[3], -20, 1e-9));
	CHECK("below the first point", near(sb_curve(x, y, 3, -120), -120, 1e-9));
	CHECK("between points", near(sb_curve(x, y, 3, -53), -53, 1e-9));
	CHECK("held above the last point", near(sb_curve(x, y, 3, 20), -10, 1e-9));
	CHECK("held from the ceiling on", near(sb_curve(x, y, 3, -4), -10, 1e-9));
}

static void test_latency(void)
{
	struct sb_params p = plain();
	struct sb *sb = sb_new();
	enum { N = 4096 };
	static float x[N];
	int i, at = 0;

	x[100] = 0.25;
	sb_configure(sb, &p);
	/* in pieces of odd sizes: the blocks are the plugin's business */
	for (i = 0; i < N; ) {
		int n = 1 + (i * 7) % 300;

		if (i + n > N)
			n = N - i;
		sb_process(sb, x + i, x + i, n);
		i += n;
	}
	for (i = 0; i < N; i++)
		if (fabs(x[i]) > fabs(x[at]))
			at = i;
	CHECK("an impulse comes out sb_latency() samples later", at == 100 + (int)sb_latency());
	CHECK("at about its height", near(x[at], 0.25, 0.03));
	sb_free(sb);
}

static void test_plain(void)
{
	struct sb_params p = plain();

	/* The split is flat within a dB; far from its frequencies much closer. */
	CHECK("2 kHz unchanged", near(sine_out(&p, 2000, -20, 48000), -20, 0.05));
	CHECK("60 Hz unchanged", near(sine_out(&p, 60, -20, 48000), -20, 0.1));
	CHECK("240 Hz within the split's ripple", near(sine_out(&p, 240, -20, 48000), -20, 1.0));
}

static void test_boost(void)
{
	struct sb_params p = plain();

	p.pre_gain = 6;
	p.pre_knee = 9;
	CHECK("the whole boost at -20 dBFS", near(sine_out(&p, 2000, -20, 96000), -14, 0.1));
	/* below that it falls slowly, to half at -96 dBFS */
	CHECK("a little less for a very quiet signal",
	      near(sine_out(&p, 2000, -58, 96000), -58 + 6 * (0.5 + 0.5 * 38 / 76), 0.1));
	/* from -15 dBFS the gain shrinks in a straight line to none at the knee */
	CHECK("less of it for a loud one", near(sine_out(&p, 2000, -3, 96000), -3 + 6 * 12.0 / 24, 0.1));
}

static void test_bands(void)
{
	struct sb_params p = plain();
	int i;

	for (i = 0; i < SB_LIST; i++) {
		p.gain[i] = 4;
		p.target[i] = -10;
	}
	/* A sine's RMS is 3 dB under its peak: at -50 dBFS RMS the make-up gain. */
	CHECK("make-up gain on a quiet band", near(sine_out(&p, 2000, -47, 96000), -43, 0.15));
	CHECK("make-up gain on quiet bass", near(sine_out(&p, 60, -47, 96000), -43, 0.3));
	/* At full scale the band is at its target: RMS -10, so peak -7. */
	CHECK("the target at full scale", near(sine_out(&p, 2000, 3, 96000), -7, 0.2));
	CHECK("the target at full scale, bass", near(sine_out(&p, 60, 3, 96000), -7, 0.3));
	p.multiband = 0;
	CHECK("bands switched off", near(sine_out(&p, 2000, -47, 96000), -47, 0.05));
}

static void test_limiter(void)
{
	struct sb_params p = plain();
	struct sb *sb = sb_new();
	enum { N = 48000 };
	static float x[N];
	double top = 0;
	int i;

	p.ceiling = -6;
	/* A quiet tone, then a burst at full scale out of nothing.  (The tone
	 * because the limiter, like the other broadband stages, is slow for
	 * the first 50 ms of signal after a start; only the clip holds then.) */
	for (i = 0; i < N; i++)
		x[i] = (i < N / 2 ? 0.02 : 1.0) * sin(2 * PI * 3000.0 * i / SB_RATE);
	sb_configure(sb, &p);
	sb_process(sb, x, x, N);
	for (i = 0; i < N; i++)
		if (fabs(x[i]) > top)
			top = fabs(x[i]);
	CHECK("nothing above the ceiling, not even at the onset", db(top) <= -6 + 0.01);
	CHECK("and it is used", db(top) >= -6.5);
	sb_free(sb);
}

static void test_odd_input(void)
{
	struct sb_params p = plain();
	struct sb *sb = sb_new();
	enum { N = 8192 };
	static float x[N];
	int i, bad = 0;

	p.pre_gain = 7;
	for (i = 0; i < SB_LIST; i++)
		p.gain[i] = 6;
	sb_configure(sb, &p);
	sb_process(sb, x, x, N);
	for (i = 0; i < N; i++)
		bad += x[i] != 0;
	CHECK("silence stays silence", bad == 0);
	for (i = 0; i < N; i++)
		x[i] = i % 3 == 0 ? 1000.0f : i % 3 == 1 ? NAN : -INFINITY;
	sb_process(sb, x, x, N);
	for (i = bad = 0; i < N; i++)
		bad += !(fabs(x[i]) <= 1.0);
	CHECK("nonsense in, samples within full scale out", bad == 0);
	memset(x, 0, sizeof(x));
	for (i = 0; i < 40; i++)
		sb_process(sb, x, x, N);
	x[0] = 0.01f;
	sb_process(sb, x, x, N);
	for (i = bad = 0; i < N; i++)
		bad += !isfinite(x[i]);
	CHECK("and it recovers", bad == 0 && fabs(x[sb_latency()]) > 0.001);
	sb_free(sb);
}

static int run_file(char **argv, int chunk)
{
	struct sb_params p;
	float *values = (float *)&p, *x;
	unsigned i, count = sizeof(p) / sizeof(float);
	FILE *f = fopen(argv[1], "r");
	struct sb *sb = sb_new();
	long n;

	if (!f)
		return perror(argv[1]), 1;
	for (i = 0; i < count; i++)
		if (fscanf(f, "%f", &values[i]) != 1)
			return fprintf(stderr, "%s: %u values wanted\n", argv[1], count), 1;
	fclose(f);
	if (!(f = fopen(argv[2], "rb")))
		return perror(argv[2]), 1;
	fseek(f, 0, SEEK_END);
	n = ftell(f) / sizeof(float);
	rewind(f);
	x = malloc(n * sizeof(float) + 1);
	if (fread(x, sizeof(float), n, f) != (size_t)n)
		return perror(argv[2]), 1;
	fclose(f);
	sb_configure(sb, &p);
	for (i = 0; i < n; i += chunk)
		sb_process(sb, x + i, x + i, n - i < chunk ? n - i : chunk);
	if (!(f = fopen(argv[3], "wb")) || fwrite(x, sizeof(float), n, f) != (size_t)n)
		return perror(argv[3]), 1;
	fclose(f);
	return 0;
}

int main(int argc, char **argv)
{
	if (argc >= 4)
		return run_file(argv, argc > 4 ? atoi(argv[4]) : 1024);
	test_curves();
	test_latency();
	test_plain();
	test_boost();
	test_bands();
	test_limiter();
	test_odd_input();
	printf(failures ? "%d FAILED\n" : "all tests passed\n", failures);
	return failures != 0;
}
