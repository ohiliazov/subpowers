# Reader reference

Run `python3 -I scripts/garmin.py COMMAND` from the skill folder. All dates use YYYY-MM-DD. Raw routes return Garmin JSON. Use --fields with comma-separated dotted paths to project objects across arrays locally. Absent paths are omitted. Inspect coverage before drawing conclusions.

| Arguments after command | Commands |
|---|---|
| Start and optional inclusive end | activities, daily, sleep, hrv, weight, weight-all, weight-goals, steps, hydration, stress, body-battery, vo2max, wellness |
| One calendar date | sleep-detail, daily-detail, hrv-detail, heart-rate, spo2, fitness-age, food, cycle, cycle-day |
| None | profile, zones, activity-types |
| Positive activity ID | activity, workouts, download |

Split raw requests into disjoint windows of 31 days or less, 28 for steps and stress. These two routes return daily statistics. For daily v2 summaries select data.calendarDate,data.movement.steps.value,data.heartRate.restingValue. For HRV use hrvSummaries.calendarDate,hrvSummaries.lastNightAvg. Weight summaries use dailyWeightSummaries.latestWeight.weight in grams. For activities select activityId,startTimeLocal,activityType.typeKey,duration,distance only as needed. Use `compare-activities FIRST_ID SECOND_ID` for compact local summaries and second-minus-first differences. For single activity details use summaryDTO.duration and summaryDTO.distance.

Download requires --output with a new .fit destination in a trusted private directory. The reader accepts a Garmin ZIP with one FIT entry, checks its header and size and never uses archive paths. File creation requires hard-link support. Response limit is 8 MiB, decompressed FIT limit 32 MiB. No archive or FIT contents are printed.

## Reports

All reports take an optional inclusive end date. --timezone accepts an installed IANA name and overrides GARMIN_TIMEZONE or the system zone. Keep Garmin's sleep calendar date and recorded local activity date even when travelling.

- check prints a plain-language result by default. Use check --json for automation. It counts records and distinct days for daily, sleep, hrv and activities across seven days ending yesterday by default. Empty, failed and untested sources differ.
- day and baseline default to today. Baseline compares one day with each preceding 7, 28 and 90 days. The three historical windows overlap. Compare wellness means, not unequal-duration activity totals.
- weekly compares the last seven completed days with the seven before them. compare and training accept --days 1 through 90 for two adjacent periods, defaulting to seven. training reads activities alone and accepts --sport with an exact type key. Compare recorded counts, minutes and kilometres within each sport. Check missing measurements first.
- Wellness means exclude missing, negative and invalid readings. Steps retain observed zeros. Sleep hours exclude naps and unconfirmed or off-wrist records. HRV is last night's average in ms. Body Battery is the daily maximum. Coverage counts records, observed_days counts valid measurements. Failed sources have no totals.

## Optional official client

The built-in reader covers the 28 GET paths reviewed in [Garmin Swagger](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/). It keeps credentials in memory. It does not expose every optional query parameter.

Only when the user explicitly wants the [official SDK and CLI](https://github.com/garmin/connect-personal-api-python) and accepts disk caching, use its documented Python 3.12+ setup in a private virtual environment outside the repository. Install before injecting any secret.

```sh
python3.12 -m venv "$HOME/.venvs/garmin-personal"
"$HOME/.venvs/garmin-personal/bin/python" -m pip install garmin-connect-personal-api-python
"$HOME/.venvs/garmin-personal/bin/gc-personal" --help
```

Use the injected variable only. Do not pass keys as arguments or use file fallback. The SDK caches bearer tokens under ~/.config/garmin by default and cannot disable that cache. Avoid this path for memory-only use.

## Check the credential source

- `environment` checks only for a well-formed GARMIN_PERSONAL_API_KEY. No network request or Keychain access. It does not expose a fingerprint or the value.
- `verify --env-only` exchanges the injected key with Garmin without requesting personal records. Missing, invalid and rejected credentials fail without Keychain fallback.
- `verify` reports the source that authenticated. `check` also reads four wellness and activity sources.
- Append `--env-only` to any data read or report to prevent fallback, even if a different account is saved on the Mac.
- To disconnect an environment key, remove it in the supplying host and restart sessions that inherited it. The skill cannot modify its parent process or revoke other copies.

See [host support](hosts.md) before discussing persistence or secure configuration.
