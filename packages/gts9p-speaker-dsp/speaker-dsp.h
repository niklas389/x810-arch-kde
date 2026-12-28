/* SPDX-License-Identifier: MIT */
#ifndef GTS9P_SPEAKER_DSP_H
#define GTS9P_SPEAKER_DSP_H

#define SB_RATE 48000		/* the only rate the chain is defined for */
#define SB_HOP 256		/* samples per block */
#define SB_EQ 10		/* EQ bands */
#define SB_LIST 12		/* dynamics bands: two bass bands, ten above */

/* One channel's tuning, in the units of the tuning table. */
struct sb_params {
	float pre_gain;		/* dB added to quiet signals */
	float pre_knee;		/* dBFS at which that gain would be gone */
	float eq_freq[SB_EQ];	/* Hz */
	float eq_width[SB_EQ];	/* Hz */
	float eq_gain[SB_EQ];	/* dB, 0: band unused */
	float highpass;		/* Hz, 0: none */
	float multiband;	/* 0: the ten bands above the bass are left alone */
	float gain[SB_LIST];	/* dB of make-up gain */
	float target[SB_LIST];	/* dBFS a band reaches at full scale */
	float attack[SB_LIST];	/* ms */
	float release[SB_LIST];	/* ms */
	float ceiling;		/* dBFS, the limiter's */
	float level;		/* 0: no level control before the limiter */
	float level_gain;	/* dB */
	float level_target;	/* dBFS (RMS) */
	float level_attack;	/* ms */
	float level_release;	/* ms */
};

struct sb;

struct sb *sb_new(void);
void sb_free(struct sb *sb);
/* Forget all signal history; the tuning stays. */
void sb_reset(struct sb *sb);
/* Take a tuning; the signal history stays. */
void sb_configure(struct sb *sb, const struct sb_params *params);
/* n samples of one channel, any n; in and out may be the same buffer. */
void sb_process(struct sb *sb, const float *in, float *out, unsigned long n);
/* Samples by which the output is late. */
unsigned sb_latency(void);

/* Parts, for the tests. */
void sb_band_curve(double gain, double target, int whole, double y[5]);
double sb_curve(const double *x, const double *y, int n, double level);

#endif
