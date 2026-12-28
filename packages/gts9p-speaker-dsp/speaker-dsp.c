/* SPDX-License-Identifier: MIT */
/*
 * The speaker processing of the Galaxy Tab S9+ as One UI does it, for one
 * channel.  Written from a description of what Samsung's SoundBooster effect
 * does in its default ("Legacy") mode.  None of its code is here.  Of its
 * numbers, only those that are the method itself: where the bands lie, the
 * crossover, the fixed times.  The tuning comes from the table on the tablet
 * at run time.
 *
 * Everything is defined for 48 kHz and blocks of 256 samples, with 1.0 as
 * full scale.  Per block, in this order:
 *
 *   boost      a slow gain for quiet signals, from the highest peak of about
 *              the last second
 *   EQ         ten peaking filters
 *   bass       the signal split at 150 and 375 Hz; a compressor each on the
 *              band below 150 Hz and on the one between, the rest untouched
 *   high-pass  4th order
 *   bands      ten bands above 375 Hz.  Their levels are measured with an
 *              FFT; the ten gains become one linear-phase filter of 512 taps,
 *              made anew every second block and faded in over 64 samples
 *   level      a broadband control on the block's RMS (idle with the
 *              tablet's tuning)
 *   limiter    on the block's peak, one block ahead of the signal
 *   clip       at full scale
 *
 * Every band's curve is the same shape: its make-up gain up to -35 dBFS, a
 * bend, then a straight line to its target at full scale; and no band leaves
 * a block above its target, whatever its attack time is.
 */
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "speaker-dsp.h"

#define HOP SB_HOP
#define NFFT 512
#define BINS (NFFT / 2 + 1)
#define BANDS 11		/* the FFT's: 0-375 Hz, which the bass part has, and ten more */
#define FADE 64
#define HELD 200		/* block peaks the boost looks back over */
#define FLOOR_DB -96.0
#define START_MS 20.0		/* attack and release until there has been signal */
#define START_LEVEL (26528.0 / 8388608.0)	/* about -50 dBFS */
#define START_SAMPLES 2400
#define PI 3.14159265358979323846

/* First and last FFT bin (93.75 Hz each) of every band: where its level is
 * measured, and where its gain is applied.  A bin at the edge to a
 * neighbouring band counts half. */
static const short MEASURE[BANDS][2] = {
	{ 0, 6 }, { 2, 9 }, { 5, 12 }, { 8, 15 }, { 11, 21 }, { 17, 34 },
	{ 30, 55 }, { 51, 77 }, { 73, 98 }, { 94, 119 }, { 115, 256 } };
static const short APPLY[BANDS][2] = {
	{ 0, 4 }, { 4, 7 }, { 7, 10 }, { 10, 13 }, { 13, 19 }, { 19, 32 },
	{ 32, 53 }, { 53, 75 }, { 75, 96 }, { 96, 117 }, { 117, 256 } };

static double to_db(double x) { return x > 0 ? 20 * log10(x) : -200.0; }
static double from_db(double d) { return pow(10.0, d / 20); }

/* Share of the old value kept per block for a time given in ms. */
static double per_block(double ms)
{
	return ms <= 0 ? 0.0 : exp(-2.2 * HOP / SB_RATE / (ms * 0.001));
}

static double clampd(double v, double lo, double hi)
{
	if (!(v >= lo))		/* also catches NaN */
		return lo;
	return v > hi ? hi : v;
}

/* Output level for an input level on a curve of n points: below the first
 * point at its slope 1, above the last one held. */
double sb_curve(const double *x, const double *y, int n, double level)
{
	int i = 0;

	while (i < n && x[i] < level)
		i++;
	if (i == 0)
		return level - x[0] + y[0];
	if (i == n)
		return y[n - 1];
	if (x[i] <= x[i - 1])
		return y[i];
	return y[i - 1] + (level - x[i - 1]) * (y[i] - y[i - 1]) / (x[i] - x[i - 1]);
}

static const double BAND_X[5] = { -96, -50, -35, -20, 0 };

/* A band's curve from its make-up gain and its target. */
void sb_band_curve(double gain, double target, int whole, double y[5])
{
	double y1 = fmin(target - 10, gain - 50);
	double step = (target - y1) / 4;
	int i;

	y[0] = fmin(gain, 5) - 96;
	y[1] = y1;
	y[2] = y1 + 2 * step + 35 <= gain ? y1 + 2 * step : gain - 35;
	y[3] = y1 + 3 * step + 20 <= gain ? y1 + 3 * step : gain - 20;
	y[4] = target;
	if (whole)		/* the bass part counts in whole dB */
		for (i = 0; i < 5; i++)
			y[i] = trunc(y[i]);
}

struct biquad {
	double b0, b1, b2, a1, a2;
	double x1, x2, y1, y2;
};

static void biquad_set(struct biquad *f, double b0, double b1, double b2, double a1, double a2)
{
	f->b0 = b0; f->b1 = b1; f->b2 = b2; f->a1 = a1; f->a2 = a2;
}

static void biquad_run(struct biquad *f, const double *in, double *out)
{
	double x1 = f->x1, x2 = f->x2, y1 = f->y1, y2 = f->y2;
	int i;

	for (i = 0; i < HOP; i++) {
		double x = in[i];
		double y = f->b0 * x + f->b1 * x1 + f->b2 * x2 - f->a1 * y1 - f->a2 * y2;

		x2 = x1; x1 = x; y2 = y1; y1 = y;
		out[i] = y;
	}
	/* A filter that has run empty must not crawl through denormals. */
	if (fabs(y1) < 1e-30 && fabs(y2) < 1e-30)
		y1 = y2 = 0;
	f->x1 = x1; f->x2 = x2; f->y1 = y1; f->y2 = y2;
}

/* The usual second-order sections ("Audio EQ Cookbook"). */
static void pole_pair(double freq, double q, double *a0, double *a1, double *a2, double *cosw)
{
	double w = 2 * PI * freq / SB_RATE, alpha = sin(w) / (2 * q);

	*cosw = cos(w);
	*a0 = 1 + alpha;
	*a1 = -2 * *cosw / *a0;
	*a2 = (1 - alpha) / *a0;
}

static void lowpass(struct biquad *f, double freq, double q)
{
	double a0, a1, a2, c;

	pole_pair(freq, q, &a0, &a1, &a2, &c);
	biquad_set(f, (1 - c) / 2 / a0, (1 - c) / a0, (1 - c) / 2 / a0, a1, a2);
}

static void highpass(struct biquad *f, double freq, double q)
{
	double a0, a1, a2, c;

	pole_pair(freq, q, &a0, &a1, &a2, &c);
	biquad_set(f, (1 + c) / 2 / a0, -(1 + c) / a0, (1 + c) / 2 / a0, a1, a2);
}

/* A peaking filter whose bandwidth is given in Hz. */
static void peaking(struct biquad *f, double freq, double width, double gain)
{
	double low = freq - width / 2, high = freq + width / 2;
	double w, alpha, a, a0;

	if (gain == 0 || !(low > 0) || !(high < SB_RATE / 2.0) || !(width > 0)) {
		biquad_set(f, 1, 0, 0, 0, 0);
		return;
	}
	w = 2 * PI * freq / SB_RATE;
	alpha = sin(w) * sinh(log(2.0) / 2 * log2(high / low) * w / sin(w));
	a = sqrt(from_db(gain));
	a0 = 1 + alpha / a;
	biquad_set(f, (1 + alpha * a) / a0, -2 * cos(w) / a0, (1 - alpha * a) / a0,
		   -2 * cos(w) / a0, (1 - alpha / a) / a0);
}

/* The band between the bass split's two frequencies: three sections that
 * share one gain.  Simple poles at both frequencies with zeros at 0 Hz and
 * at half the rate, a low-pass pole pair at the upper frequency, a
 * high-pass one at the lower. */
#define SPLIT_LOW 150.0
#define SPLIT_HIGH 375.0
#define MID_GAIN 0.023992626
#define MID_LEAK (1.0 / 16)	/* of that band, past its compressor */

static void midband(struct biquad f[3])
{
	double tl = tan(PI * SPLIT_LOW / SB_RATE), th = tan(PI * SPLIT_HIGH / SB_RATE);
	double pl = (1 - tl) / (1 + tl), ph = (1 - th) / (1 + th);
	double a0, a1, a2, c;

	biquad_set(&f[0], MID_GAIN, 0, -MID_GAIN, -(pl + ph), pl * ph);
	pole_pair(SPLIT_HIGH, 1.0, &a0, &a1, &a2, &c);
	biquad_set(&f[1], MID_GAIN, 2 * MID_GAIN, MID_GAIN, a1, a2);
	pole_pair(SPLIT_LOW, 1.0, &a0, &a1, &a2, &c);
	biquad_set(&f[2], MID_GAIN, -2 * MID_GAIN, MID_GAIN, a1, a2);
}

/* The broadband gain stage that the boost, the level control and the
 * limiter share. */
enum detector { PEAK = 1, RMS = 2, HELD_PEAK = 3 };

struct stage {
	enum detector detector;
	int points;
	double x[5], y[5];
	double attack, release;
	int ahead;			/* the signal is one block late */
	/* state */
	int starting, heard, count;
	double gain, previous, applied;
	double peaks[HELD];
	int peak_at;
	double held;
	double late[HOP];
};

static void stage_reset(struct stage *s)
{
	s->starting = 1;
	s->heard = 0;
	s->count = 0;
	s->gain = s->detector == PEAK ? 1.0 : 1.4;
	s->previous = 1.0;
	s->applied = 1.0;
	memset(s->peaks, 0, sizeof(s->peaks));
	s->peak_at = 0;
	s->held = 0;
	memset(s->late, 0, sizeof(s->late));
}

static void stage_run(struct stage *s, double *x)
{
	double peak = 0, energy = 0, level, db, target, share, goal, from;
	double attack = s->attack, release = s->release;
	int i;

	for (i = 0; i < HOP; i++) {
		double v = fabs(x[i]);

		if (v > peak)
			peak = v;
		energy += x[i] * x[i];
	}
	if (s->detector == RMS) {
		level = sqrt(energy / HOP);
	} else if (s->detector == PEAK) {
		level = peak;
	} else {
		double highest = 0;

		s->peaks[s->peak_at] = peak;
		s->peak_at = (s->peak_at + 1) % HELD;
		for (i = 0; i < HELD; i++)
			if (s->peaks[i] > highest)
				highest = s->peaks[i];
		s->held = 0.9 * s->held + 0.1 * highest;
		level = s->held;
	}
	if (s->starting) {
		if (sqrt(energy / HOP) >= START_LEVEL)
			s->heard = 1;
		if (s->heard)
			s->count += HOP;
		if (s->count >= START_SAMPLES)
			s->starting = 0;
		attack = release = per_block(START_MS);
	}
	db = fmax(FLOOR_DB, to_db(level));
	target = from_db(sb_curve(s->x, s->y, s->points, db) - db);
	share = target <= s->gain ? attack : release;
	s->gain = share * s->gain + (1 - share) * target;
	/* The lower of this block's gain and the last one's, reached in a
	 * straight line over the block. */
	goal = fmin(s->gain, s->previous);
	s->previous = s->gain;
	from = s->applied;
	s->applied = goal;
	for (i = 0; i < HOP; i++) {
		double ramp = from + (goal - from) * i / HOP;
		double v = x[i];

		if (s->ahead) {
			double late = s->late[i];

			s->late[i] = v;
			v = late;
		}
		x[i] = v * ramp;
	}
}

/* One of the two bass compressors. */
struct bassband {
	double y[5];
	double attack, release;
	int blocks;			/* the RMS is taken over this many */
	/* state */
	double energy[8];
	double gain_db, applied;
};

static void bassband_reset(struct bassband *b)
{
	memset(b->energy, 0, sizeof(b->energy));
	b->gain_db = 0;
	b->applied = 1.0;
}

static void bassband_run(struct bassband *b, const double *in, double *out)
{
	double energy = 0, sum = 0, db = FLOOR_DB, target, share, goal, from;
	int i;

	for (i = 0; i < HOP; i++)
		energy += in[i] * in[i];
	for (i = 0; i + 1 < b->blocks; i++)
		b->energy[i] = b->energy[i + 1];
	b->energy[b->blocks - 1] = energy;
	for (i = 0; i < b->blocks; i++)
		sum += b->energy[i];
	if (sum > 0)
		db = fmax(FLOOR_DB, to_db(sqrt(sum / (b->blocks * HOP))));
	target = sb_curve(BAND_X, b->y, 5, db) - db;
	share = target <= b->gain_db ? b->attack : b->release;
	b->gain_db = b->gain_db * share + target * (1 - share);
	if (db + b->gain_db > b->y[4])
		b->gain_db = b->y[4] - db;
	goal = from_db(b->gain_db);
	from = b->applied;
	b->applied = goal;
	for (i = 0; i < HOP; i++)
		out[i] = in[i] * (from + (goal - from) * i / HOP);
}

/* The ten bands above the bass. */
struct bands {
	double y[BANDS][5];
	double target[BANDS], attack[BANDS], release[BANDS];
	/* fixed */
	float window[NFFT], taper[NFFT];
	float measure[BANDS][BINS], apply[BANDS][BINS];
	double cosine[NFFT / 2], sine[NFFT / 2];
	/* state */
	double gain[BANDS];
	float before[HOP];		/* the block before this one */
	float history[3 * HOP];
	float filter[NFFT];		/* reversed: filter[m] meets history[i + m] */
	int renew;
};

/* In place, n a power of two; sign -1 forward, +1 backward (unscaled). */
static void fft(const struct bands *b, double *re, double *im, int sign)
{
	int i, j, len, k;

	for (i = 1, j = 0; i < NFFT; i++) {
		int bit = NFFT >> 1;

		for (; j & bit; bit >>= 1)
			j ^= bit;
		j ^= bit;
		if (i < j) {
			double t = re[i]; re[i] = re[j]; re[j] = t;
			t = im[i]; im[i] = im[j]; im[j] = t;
		}
	}
	for (len = 2; len <= NFFT; len <<= 1) {
		int step = NFFT / len;

		for (i = 0; i < NFFT; i += len) {
			for (k = 0; k < len / 2; k++) {
				double wr = b->cosine[k * step], wi = sign * b->sine[k * step];
				double ur = re[i + k], ui = im[i + k];
				double vr = re[i + k + len / 2] * wr - im[i + k + len / 2] * wi;
				double vi = re[i + k + len / 2] * wi + im[i + k + len / 2] * wr;

				re[i + k] = ur + vr; im[i + k] = ui + vi;
				re[i + k + len / 2] = ur - vr; im[i + k + len / 2] = ui - vi;
			}
		}
	}
}

static void edges(float out[BANDS][BINS], const short range[BANDS][2])
{
	int band, bin;

	for (band = 0; band < BANDS; band++) {
		int first = range[band][0], last = range[band][1];

		for (bin = 0; bin < BINS; bin++)
			out[band][bin] = bin < first || bin > last ? 0 : 1;
		if (band > 0)
			out[band][first] = 0.5;
		if (band < BANDS - 1)
			out[band][last] = 0.5;
	}
}

static void bands_init(struct bands *b)
{
	int i;

	for (i = 0; i < NFFT / 2; i++) {
		b->cosine[i] = cos(2 * PI * i / NFFT);
		b->sine[i] = sin(2 * PI * i / NFFT);
	}
	for (i = 0; i < NFFT; i++) {
		b->window[i] = sin(PI * (i + 0.5) / NFFT);
		b->taper[i] = i == 0 ? 0 : 0.54 - 0.46 * cos(2 * PI * (i - 1) / (NFFT - 2));
	}
	edges(b->measure, MEASURE);
	edges(b->apply, APPLY);
	for (i = 0; i < BANDS; i++)
		for (int bin = 0; bin < BINS; bin++)
			b->measure[i][bin] *= b->measure[i][bin];	/* of the power */
}

static void bands_reset(struct bands *b)
{
	int i;

	for (i = 0; i < BANDS; i++)
		b->gain[i] = 1.0;
	memset(b->before, 0, sizeof(b->before));
	memset(b->history, 0, sizeof(b->history));
	memset(b->filter, 0, sizeof(b->filter));
	b->filter[NFFT - 1 - HOP] = 1.0;	/* straight through, as late as any other */
	b->renew = 0;
}

/* The filter that has the given gain in every band. */
static void bands_design(const struct bands *b, const double *gain, float *reversed)
{
	double re[NFFT], im[NFFT];
	int band, bin, i;

	for (bin = 0; bin < BINS; bin++) {
		double g = 0;

		for (band = 0; band < BANDS; band++)
			g += gain[band] * b->apply[band][bin];
		re[bin] = g;
		if (bin > 0 && bin < NFFT / 2)
			re[NFFT - bin] = g;
	}
	memset(im, 0, sizeof(im));
	fft(b, re, im, 1);
	/* Its middle, which the transform leaves at index 0, goes to tap 256. */
	for (i = 0; i < NFFT; i++) {
		double tap = re[(i + NFFT / 2) % NFFT] / NFFT * b->taper[i];

		reversed[NFFT - 1 - i] = tap;
	}
}

__attribute__((optimize("O3", "fast-math")))
static void bands_filter(const float *history, const float *reversed, double *out, int count)
{
	int i, m;

	for (i = 0; i < count; i++) {
		const float *h = history + i;
		float sum = 0;

		for (m = 0; m < NFFT; m++)
			sum += reversed[m] * h[m];
		out[i] = sum;
	}
}

static void bands_run(struct bands *b, double *x)
{
	double re[NFFT], im[NFFT], power[BINS], gain[BANDS];
	int band, bin, i;

	for (i = 0; i < HOP; i++) {
		re[i] = b->before[i] * b->window[i];
		re[HOP + i] = x[i] * b->window[HOP + i];
		b->before[i] = x[i];
	}
	memset(im, 0, sizeof(im));
	fft(b, re, im, -1);
	for (bin = 0; bin < BINS; bin++)
		power[bin] = re[bin] * re[bin] + im[bin] * im[bin];
	for (band = 0; band < BANDS; band++) {
		double energy = 0, level, db, target, share;

		for (bin = MEASURE[band][0]; bin <= MEASURE[band][1]; bin++)
			energy += power[bin] * b->measure[band][bin];
		level = sqrt(energy) / (NFFT / 2);
		db = fmax(FLOOR_DB, to_db(level));
		target = from_db(sb_curve(BAND_X, b->y[band], 5, db) - db);
		share = b->gain[band] - target > 0 ? b->attack[band] : b->release[band];
		b->gain[band] = target + (b->gain[band] - target) * share;
		gain[band] = level * b->gain[band] <= b->target[band]
			? b->gain[band] : b->target[band] / level;
	}
	memmove(b->history, b->history + HOP, 2 * HOP * sizeof(float));
	for (i = 0; i < HOP; i++)
		b->history[2 * HOP + i] = x[i];
	if (!b->renew) {
		bands_filter(b->history, b->filter, x, HOP);
	} else {
		float fresh[NFFT];
		double old[FADE];

		bands_design(b, gain, fresh);
		bands_filter(b->history, fresh, x, HOP);
		bands_filter(b->history, b->filter, old, FADE);
		for (i = 0; i < FADE; i++)
			x[i] += (old[i] - x[i]) * (FADE - 1 - i) / FADE;
		memcpy(b->filter, fresh, sizeof(fresh));
	}
	b->renew = !b->renew;
}

struct sb {
	struct stage boost, level, limiter;
	int has_level, has_bands;
	struct biquad eq[SB_EQ];
	struct biquad low[2], mid[3], high[2], cut[2];
	int has_cut;
	struct bassband bass[2];
	struct bands bands;
	/* stream */
	float in[HOP], out[HOP];
	int at;
};

static void filters_clear(struct biquad *f, int n)
{
	while (n--) {
		f->x1 = f->x2 = f->y1 = f->y2 = 0;
		f++;
	}
}

void sb_reset(struct sb *sb)
{
	stage_reset(&sb->boost);
	stage_reset(&sb->level);
	stage_reset(&sb->limiter);
	filters_clear(sb->eq, SB_EQ);
	filters_clear(sb->low, 2);
	filters_clear(sb->mid, 3);
	filters_clear(sb->high, 2);
	filters_clear(sb->cut, 2);
	bassband_reset(&sb->bass[0]);
	bassband_reset(&sb->bass[1]);
	bands_reset(&sb->bands);
	memset(sb->in, 0, sizeof(sb->in));
	memset(sb->out, 0, sizeof(sb->out));
	sb->at = 0;
}

void sb_configure(struct sb *sb, const struct sb_params *p)
{
	double gain = clampd(p->pre_gain, 0, 15), knee = clampd(p->pre_knee, 6, 12);
	double ceiling = clampd(p->ceiling, -20, 0);
	double lg = clampd(p->level_gain, 0, 20), lt = clampd(p->level_target, -20, 0);
	struct stage *s;
	int i;

	/* The boost: its gain below -15 dBFS, less above, none at the knee. */
	s = &sb->boost;
	s->detector = HELD_PEAK;
	s->points = 5;
	s->x[0] = -96; s->x[1] = -20; s->x[2] = -15; s->x[3] = knee; s->x[4] = knee + 3;
	s->y[0] = -96 + gain / 2; s->y[1] = gain - 20; s->y[2] = gain - 15;
	s->y[3] = knee; s->y[4] = knee + 3;
	s->attack = per_block(100);
	s->release = per_block(500);
	s->ahead = 0;

	for (i = 0; i < SB_EQ; i++)
		peaking(&sb->eq[i], p->eq_freq[i], p->eq_width[i], clampd(p->eq_gain[i], -20, 20));

	/* 4th-order Butterworth each: two sections with these Q. */
	lowpass(&sb->low[0], SPLIT_LOW, 0.5412);
	lowpass(&sb->low[1], SPLIT_LOW, 1.3066);
	highpass(&sb->high[0], SPLIT_HIGH, 0.5412);
	highpass(&sb->high[1], SPLIT_HIGH, 1.3066);
	midband(sb->mid);
	sb->has_cut = p->highpass >= 10 && p->highpass <= 1000;
	if (sb->has_cut) {
		highpass(&sb->cut[0], p->highpass, 0.5412);
		highpass(&sb->cut[1], p->highpass, 1.3066);
	}

	for (i = 0; i < 2; i++) {
		struct bassband *b = &sb->bass[i];

		sb_band_curve(clampd(p->gain[i], -30, 30), clampd(p->target[i], -30, 0), 1, b->y);
		b->attack = per_block(clampd(p->attack[i], 0, 2000));
		b->release = per_block(clampd(p->release[i], 0, 2000));
		b->blocks = i == 0 ? 7 : 1;
	}

	sb->has_bands = p->multiband != 0;
	for (i = 0; i < BANDS; i++) {
		/* The FFT's lowest band belongs to the bass part: left alone. */
		double g = i ? clampd(p->gain[i + 1], -30, 30) : 0;
		double t = i ? clampd(p->target[i + 1], -30, 0) : 0;

		sb_band_curve(g, t, 0, sb->bands.y[i]);
		sb->bands.target[i] = from_db(t);
		sb->bands.attack[i] = i ? per_block(clampd(p->attack[i + 1], 0, 2000)) : 0;
		sb->bands.release[i] = i ? per_block(clampd(p->release[i + 1], 0, 2000)) : 0;
	}

	sb->has_level = p->level != 0;
	s = &sb->level;
	s->detector = RMS;
	s->points = 4;
	s->x[0] = -96; s->x[1] = -70; s->x[2] = lt - 3 - lg; s->x[3] = 0;
	s->y[0] = -96 + lg / 3; s->y[1] = lg - 70; s->y[2] = lt - 3; s->y[3] = lt;
	s->attack = per_block(clampd(p->level_attack, 0, 500));
	s->release = per_block(clampd(p->level_release, 0, 2000));
	s->ahead = 0;

	s = &sb->limiter;
	s->detector = PEAK;
	s->points = 3;
	s->x[0] = -96; s->x[1] = ceiling; s->x[2] = 6;
	s->y[0] = -96; s->y[1] = ceiling; s->y[2] = ceiling;
	s->attack = 0;
	s->release = per_block(50);
	s->ahead = 1;
}

struct sb *sb_new(void)
{
	static const struct sb_params none = { .pre_knee = 6 };
	struct sb *sb = calloc(1, sizeof(*sb));

	if (!sb)
		return NULL;
	bands_init(&sb->bands);
	sb_configure(sb, &none);
	sb_reset(sb);
	return sb;
}

void sb_free(struct sb *sb)
{
	free(sb);
}

static void block(struct sb *sb, const float *in, float *out)
{
	double x[HOP], low[HOP], mid[HOP], high[HOP];
	int i;

	for (i = 0; i < HOP; i++)
		x[i] = isfinite(in[i]) ? in[i] : 0;
	stage_run(&sb->boost, x);
	for (i = 0; i < SB_EQ; i++)
		biquad_run(&sb->eq[i], x, x);
	biquad_run(&sb->low[0], x, low);
	biquad_run(&sb->low[1], low, low);
	biquad_run(&sb->mid[0], x, mid);
	biquad_run(&sb->mid[1], mid, mid);
	biquad_run(&sb->mid[2], mid, mid);
	biquad_run(&sb->high[0], x, high);
	biquad_run(&sb->high[1], high, high);
	for (i = 0; i < HOP; i++)
		x[i] = high[i] + mid[i] * MID_LEAK;
	bassband_run(&sb->bass[0], low, low);
	bassband_run(&sb->bass[1], mid, mid);
	for (i = 0; i < HOP; i++)
		x[i] += low[i] + mid[i];
	if (sb->has_cut) {
		biquad_run(&sb->cut[0], x, x);
		biquad_run(&sb->cut[1], x, x);
	}
	if (sb->has_bands)
		bands_run(&sb->bands, x);
	if (sb->has_level)
		stage_run(&sb->level, x);
	stage_run(&sb->limiter, x);
	for (i = 0; i < HOP; i++)
		out[i] = x[i] > 1 ? 1 : x[i] < -1 ? -1 : x[i];
}

void sb_process(struct sb *sb, const float *in, float *out, unsigned long n)
{
	unsigned long i;

	for (i = 0; i < n; i++) {
		float v = in[i];

		out[i] = sb->out[sb->at];
		sb->in[sb->at] = v;
		if (++sb->at == HOP) {
			block(sb, sb->in, sb->out);
			sb->at = 0;
		}
	}
}

/* A block to collect one, the band filter's middle, the limiter's block. */
unsigned sb_latency(void)
{
	return HOP + (HOP + 1) + HOP;
}
