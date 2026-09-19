# Dialogue cleanup auditions

Hong Kong now supports reversible moderate and strong cleanup takes in the shared Voice Lab.
The listener approved Strong across the audition set. Production rollout is paused at the user's
request. The 2026-09-17 audition import changed no selected keeper or installed game audio.

The previous pipeline repaired abrupt endings and normalized delivery toward -14 LUFS using
constant gain plus a peak limiter (up to 6 dB allowed reduction). It did not apply the requested
upper-mid EQ, active de-essing or high shelf. Its output can be substantially louder than the
original source take. A source-volume audition must not be described as preserving that older
game mix level.

## Treatments and loudness

The strong reference, labelled D, uses:

```text
equalizer=f=3300:t=q:w=1:g=-4,deesser=i=0.55:m=0.875:f=0.6,treble=f=6500:g=-2
```

M uses a -2.5 dB bell, `deesser=i=0.42:m=0.916667:f=0.6` and a -1 dB shelf.
The normalized de-esser controls are not frequencies in Hz or dB thresholds. Each render
tests that stage alone using decoded sample hashes and filtered-band RMS, independent of EQ.
Lack of sample changes is reported, not hidden by a successful whole-chain comparison.

Cleanup uses the existing source take before the older delivery gain/limiter. It applies only
constant makeup gain to recover that take's measured integrated loudness. Clips shorter than
three seconds use RMS instead; silence is not amplified. The gain is limited to 6 dB and to
available peak headroom. The default ceiling is -1 dBTP, with an initial 0.2 dB margin.
Both float WAV and final Vorbis q8 output are measured. Codec overshoot reduces static gain
and causes a fresh encode from the lossless intermediate, never a lossy-to-lossy retry.
There is no additional limiter, loudness target, time stretch, pitch adjustment or channel fold.

`original.wav` retains the source's decoded level. `processed.wav` is the cleanup result.
`matched-original.wav` is an additional constant-gain control for cases where peak headroom
prevents restoration. Its separate label avoids silently lowering the original comparison.
Reports record achieved gain, requested gain, shortfall, source hashes, exact recipe, formats,
duration, LUFS, sample/true peaks, isolated de-esser measurements and FFmpeg version.

Seven speakers were tested on 2026-09-17 with two strengths each: narrator, Duncan, Gobbet,
Is0bel, Racter, Kindly Cheng and Gaichu. All 14 isolated de-esser tests changed decoded samples.
Every delivered variant stayed below -1 dBTP. Strong matched Duncan, Is0bel and Racter's source
level within 0.01 dB. Kindly Cheng was 0.25 dB lower; Gobbet, Gaichu and narrator required
approximately 0.85, 1.03 and 1.24 dB headroom shortfalls. These are measurements, not listening
evidence of improved clarity or naturalness.

Compared with the old limited game files, the strong outputs were 0.88 to 5.03 dB quieter.
Voice Lab displays this measured difference separately. Retaining the older game loudness
may require a different performance, a different treatment, or an explicitly reviewed dynamics
tradeoff. Do not quietly add limiting to hide the difference or apply this preset to all voices.

## Voice Lab and generation

In the shared Voice Lab, choose Hong Kong and open a character's dialogue. Each original take
has **Clean moderate** and **Clean strong** in its **⋯** menu. These render alternate takes without replacing the original
or changing the keeper. Open **Measurements and A/B** on a result for original, matched-control
and game-encode playback. Click the take's name to select it through the usual keeper workflow.
The original remains selectable and cannot be deleted while cleanup takes reference it.
Processing an existing cleanup variant resolves back to its original, preventing cumulative EQ.

**Dialogue cleanup auditions** exposes both recipes and an optional Generate/Retake preference.
The preference adds an unselected cleanup candidate alongside each requested generation and
preserves the existing speaker, edited script, direction prefix and exact qualified output key.
The original generation is saved even if cleanup fails, so retries must use the cleanup menu rather than
purchase the performance again. Provider bytes are preserved for new Hong Kong takes; any
existing end-click fade is written to lossless WAV before further processing. The raw provider
audio is also playable in the take's menu. Voice names remain unchanged in the compact take
label; processing settings and errors appear only in the menu. New filenames retain the existing
key, voice ID and numeric timestamp format, without added suffixes. Exclusive creation advances
to the next free numeric timestamp if two requests would otherwise overwrite the same file.

## Pack and runtime contract

A processed take has a `processing` record identifying its original take, source SHA256,
bundle report SHA256, treatment, delivery file and measurements. Its `file` is the float WAV.
The builder verifies the source, bundle and report, then copies the already measured OGG.
It does not run that delivery through the older -14 LUFS gain/limiter or encode it again.
The usual source-path hash names the clip; all original actor/segment/variant keys remain intact.
Invalid provenance or encode failure stops the build before replacing the manifest.

Validation covered a complete staged Hong Kong pack with seven real strong takes selected,
19,925 runtime keys and 27,987 clips. All seven preview hashes matched the staged delivery.
The actual .NET 3.5 `VoicePack` loader resolved all seven expected keys and verified file hashes.
A synthetic stereo fixture checks sample-rate, channel and timing preservation plus explicit
actor/variant routing. Native Windows Chrome decoded the original, WAV and OGG to the same
sample count in a DOM fixture. This is not an in-game listening or Unity playback test.

## Resource limits and commands

Workers and command-line pack builds run serially with a shared advisory lock, under a verified
systemd user cgroup quota of 50% of one CPU core, 512 MiB memory and a 120-second job deadline.
The user approved raising the quota from 25% to 50% on 2026-09-19.
FFmpeg uses one decoder/filter thread. A conflicting audio job sleeps while waiting for the shared
lock, for up to ten minutes. Its 120-second processing deadline starts after acquiring the lock.
The service and client deadlines include both allowances, and termination cleans up the whole
worker process group. The worker refuses to run without
the enforced quota on this Linux/WSL workflow. Existing completed bundles are reusable.

From this repository:

```bash
python3 tools/voice_cleanup.py app/audio/hk/CHARACTER/takes/TAKE.mp3 --strength strong --out app/audio/hk/_cleanup/TRIAL
python3 tools/test_voice_cleanup.py
python3 tools/test_audio_budget.py
python3 tools/build_voicepack.py hk
```

The shared Voice Lab adapter lives in the parent private voices repository. To open it, run
`npm run dev` from that repository only if your server is not already running, then open
`http://localhost:3719/lab/lab.html?game=srr-hk`. Reload for UI changes. A server started directly
with `lab/server.py` needs a restart for Python changes; the normal dev watcher reloads itself.
No server should be started or restarted on the user's behalf without their request.
