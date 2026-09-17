# Voice provider recheck — September 6, 2026

## Five unavailable voices: direct generation tests

Each voice was submitted directly to Magnific using its original shared-catalog voice, Eleven v3, and the neutral test sentence “This is a voice availability test.” The request reached Magnific directly; Voice Lab’s cached legacy check was not used. All five requests returned **“Voice not found or not available.”** No audio creation was returned.

| Character | Locked voice | Direct provider result |
|---|---|---|
| Waiter | Henry Carter | Not found or not available |
| Elder Ip | Sipho Dlamini | Not found or not available |
| Jivebert | Noah Jackson | Not found or not available |
| Producer | Selene Vex | Not found or not available |
| Exec | Grace O'Neil | Not found or not available |

All five names and identifiers are also absent from the freshly fetched Magnific shared catalog, and none is in the four private My Voices. This establishes **current unavailability**. It does not prove that the voices are permanently retired. No exact-name counterpart appeared among the checked ElevenLabs English shared or account voices; Magnific does not supply the underlying ElevenLabs identifier, so alternate-name equivalence remains unproven.

## Catalog comparison

- **Magnific:** 599 live shared voices, unchanged from the saved catalog. Zero newly added, restored or newly missing voices. No new or restored Magnific previews were required; no preview retries remain pending.
- **ElevenLabs:** checked 10,253 English shared listings across 103 pages, plus account voices. There are **23 listings with provider dates after the previous saved refresh** and two older voices newly found by the established catalog searches.
- Previous ElevenLabs refresh: **2026-09-04 21:32 CEST**. Current inventory fetched: **2026-09-06 15:36 CEST**.
- All 25 additions are now in Voice Lab. The direct ElevenLabs catalog contains 641 live voices. No previously live catalog voices became unavailable, and no legacy voices were restored.
- Every new preview was retrieved from its provider-supplied URL and decoded successfully. Voice Lab keeps those original URLs; no generation quota was spent creating duplicate ElevenLabs previews.
- Character voice assignments and voice locks were not changed.

## New English listings since the saved refresh

The dates below are the listing dates supplied by the ElevenLabs API. The comparison covers the English library used by this project, not every language.

| Voice | Gender | Accent | Listing date | Preview |
|---|---|---|---|
| Poppy - Bright and Dynamic | female | british | 2026-09-06 01:40 CEST | [Listen](https://api.us.elevenlabs.io/v1/voices/84fzuBWFLVJkKssGvKAV/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJjdXN0b20iLCJ3b3Jrc3BhY2VfaWQiOiIxZGEwNmVhNjc5YTU0OTc1YWQ5NmEyMjIxZmU2NTMwZCIsImZpbGVuYW1lIjoibkRDMDhjN0F3S0ptVUVMWnVHZ3cubXAzIiwidGltZXN0YW1wIjoxNzg4Njk5NjAwMDAwMDAwfQ%3D%3D) |
| Kieran - Energetic and Dynamic | male | british | 2026-09-06 01:39 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/1da06ea679a54975ad96a2221fe6530d/voices/Qgg2Tb3UNSkQVZcrV4H0/57f4e5a8-cb5b-4677-900d-e4a64d005843.mp3) |
| Archie - Energetic and Dynamic | male | british | 2026-09-06 01:38 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/1da06ea679a54975ad96a2221fe6530d/voices/uGA0BTw0auurBhSTFN7g/c96c9a00-fa60-4122-83b4-2b236bcb8dd3.mp3) |
| Kavya - Clear and Articulate | female | indian | 2026-09-06 01:37 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/1da06ea679a54975ad96a2221fe6530d/voices/O0HDGZKCNpSHnOXD6aq6/2f219b56-ce22-428b-9355-61fd79463061.mp3) |
| Siddharth - Deep and Clear | male | indian | 2026-09-06 01:36 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/1da06ea679a54975ad96a2221fe6530d/voices/uXyz4TK9DrupDXnf2LE4/8f3f0686-32c1-4234-9bb5-1cea21f51cd1.mp3) |
| Arjun - Warm and Clear | male | indian | 2026-09-06 01:35 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/1da06ea679a54975ad96a2221fe6530d/voices/hEVeuEwuN5rfDgwQ85v8/82d47ba3-6408-4c1b-b034-d8304392a677.mp3) |
| Ananya - Smooth and Clear | female | indian | 2026-09-06 01:34 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/1da06ea679a54975ad96a2221fe6530d/voices/tm4rC0Q4St1T4Nq6wyLZ/6c3e553e-5520-4680-8749-6ecf376b36c2.mp3) |
| Klara - Tech Executive & Scientist | female | american | 2026-09-05 21:31 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/6aba21e11df44e59bbe8486e92bdb7e5/voices/KLdWtAstZMPBbfqaBs59/XlbzAJ1XBdVdIsrnLeHK.mp3) |
| Matthew Schmitz - Old Outlaw Cowboy | male | american | 2026-09-05 19:59 CEST | [Listen](https://api.us.elevenlabs.io/v1/voices/dWi43pgmQOjZTMYtl9lg/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJjdXN0b20iLCJ3b3Jrc3BhY2VfaWQiOiJkMzA5ZWEyNTY4M2Q0ZDk3YjkyZTQ0NzcyYTQzMGM3NCIsImZpbGVuYW1lIjoiWXN0dGVhQzBuZnFGSmhZTmFpZXAubXAzIiwidGltZXN0YW1wIjoxNzg4Njk5NjAwMDAwMDAwfQ%3D%3D) |
| Jawhny - Professional great for Podcasts | male | american | 2026-09-05 19:58 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/f9e8c4ce6dc2481a8b4cde940e115e21/voices/3S9naCjn5idCdcYA6Ojp/y4OdzIoZHRlxMhidtAGr.mp3) |
| Colette - Call center agent | female | american | 2026-09-05 19:55 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/bb3de32d375e4462a5d1aebc77eb7b0a/voices/1F6ICYcG1L87qIjB4n2t/LQUReBsUys793as3txRV.mp3) |
| Hashmi | male | indian | 2026-09-05 19:52 CEST | [Listen](https://api.us.elevenlabs.io/v1/voices/zFCKaRYKuQ9pPFFgSQhP/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJjdXN0b20iLCJ3b3Jrc3BhY2VfaWQiOiI2YzYzNjIyMWYxNjM0MDFhODIxNDk3OWNiMTQ5YWYxMyIsImZpbGVuYW1lIjoiN2Q3MDAwZDYtYzIzYi00NzY0LWE3NTUtOThmZjdmMjlmMjEwLm1wMyIsInRpbWVzdGFtcCI6MTc4ODY5OTYwMDAwMDAwMH0%3D) |
| Nicola | female | american | 2026-09-05 19:38 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/8977be35af9348f0acab7ce12204fe29/voices/z5qaXwSY3kxWLk1ziZOr/0f624b7f-cf4b-4d4a-ae2e-50184f488c04.mp3) |
| Willow - Warm Southern Alto | female | us southern | 2026-09-05 18:59 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/bb3de32d375e4462a5d1aebc77eb7b0a/voices/SghYLzHiVHKikC7viQh2/MCkvJk2mm49X1E95EdT4.mp3) |
| Karthik | male | indian | 2026-09-05 18:23 CEST | [Listen](https://api.us.elevenlabs.io/v1/voices/jTTfIxmppkp2m2wYhssT/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJjdXN0b20iLCJ3b3Jrc3BhY2VfaWQiOiJhMzYxN2ZmZWU2N2E0YTFmODk3NjdiYmU3YjEyMWVjYSIsImZpbGVuYW1lIjoiNmI4Njc5NWYtMzYzNy00MzI1LTk3ZTAtMmMxOWIxNjJiNTgxLm1wMyIsInRpbWVzdGFtcCI6MTc4ODY5OTYwMDAwMDAwMH0%3D) |
| Daniel - Elegant, Chill | male | american | 2026-09-05 17:33 CEST | [Listen](https://api.us.elevenlabs.io/v1/voices/NR7OTAKARHMcW2eDvcOc/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJjdXN0b20iLCJ3b3Jrc3BhY2VfaWQiOiJmZDdlMTFkZmQ1NTc0Y2E1YjJiN2E4NDNlZjE3NDY5YSIsImZpbGVuYW1lIjoiYjR1c2pMWk5VMXdhRGJRZlduc0YubXAzIiwidGltZXN0YW1wIjoxNzg4Njk5NjAwMDAwMDAwfQ%3D%3D) |
| Schemaja | male | german | 2026-09-05 16:36 CEST | [Listen](https://api.us.elevenlabs.io/v1/voices/40lgdJOC1ND7hPOQX92p/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJjdXN0b20iLCJ3b3Jrc3BhY2VfaWQiOiI5Y2MxOTBkMjk3ZGY0ZjQyODk2YzFjNzliZDY5OTJkOCIsImZpbGVuYW1lIjoiem5RWGpmNDdaV05NNE9PQ0JNeG4ubXAzIiwidGltZXN0YW1wIjoxNzg4Njk5NjAwMDAwMDAwfQ%3D%3D) |
| Alex John - Crisp, Clear, Neutral | male | british | 2026-09-05 15:21 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/960b32dbda244202b9004bd3e16651c3/voices/I8IkFrvxuVnP07sx7Lbk/2e95bfaf-a4e0-459c-b785-68e160762a06.mp3) |
| Lajos - Hungarian Accent | male | received pronunciation | 2026-09-05 14:55 CEST | [Listen](https://api.us.elevenlabs.io/v1/voices/tMSJwjBGNGcJ7WVIJhg4/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJjdXN0b20iLCJ3b3Jrc3BhY2VfaWQiOiJmYmY5MjA3MGE2YTE0NmU0YjQ3NzgzZmEwYWM5M2ZmYyIsImZpbGVuYW1lIjoiMzFkNjEyYTgtOTRhMi00NTdiLWJlOGUtMGY0OTY3ZTg3MWZiLm1wMyIsInRpbWVzdGFtcCI6MTc4ODY5OTYwMDAwMDAwMH0%3D) |
| Max - USA Energetic Animated Cartoon | male | american | 2026-09-05 12:08 CEST | [Listen](https://api.us.elevenlabs.io/v1/voices/467tX2b9Bky3cD6jXpNa/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJjdXN0b20iLCJ3b3Jrc3BhY2VfaWQiOiJjYjM2Y2ZlNjA3MmM0MTJjODcyMmU0NDg4NWRlZDY2YiIsImZpbGVuYW1lIjoiZGQwNmVhNVczY0tnSkwxRW9pQlcubXAzIiwidGltZXN0YW1wIjoxNzg4Njk5NjAwMDAwMDAwfQ%3D%3D) |
| Lana - Narration, Calm, Storytelling | female | american | 2026-09-05 05:55 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/c1785b8d4e6b4891932293d21012fb83/voices/1tEdumyb3zz3XJTISR2O/6e90b351-eeb1-470c-a641-1b6ae9d0649a.mp3) |
| Fil - Warm Versatile Commercial | male | american | 2026-09-05 03:07 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/61486d4733414d008a20a6d982669337/voices/g13eU1vqqPnKUayNR22I/wBRlZZk3rMrI2oP1yqbs.mp3) |
| Kitty - Sweet, Sultry & Playful | female | american | 2026-09-05 00:24 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/48038530438d4b8f8cbb6bd7d5df8a6d/voices/oqZQnEg1WK3eXtOOW4x8/PolCiIoMOoi3PO2Y1JZH.mp3) |

## Older voices newly surfaced by the searches

| Voice | Listing date | Preview |
|---|---|---|
| Russ - Deep American Narrator | 2026-08-31 16:45 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/cf04c5e5b0214ca4b39089a5ae853ae3/voices/t0eCaS57KWbQQc1wRkah/lwb12X8Wm4zggwMFhXvO.mp3) |
| Mosquito Freemen - Regal & Charismatic | 2026-09-04 20:27 CEST | [Listen](https://storage.googleapis.com/eleven-public-prod/database/workspace/7d4c129ffe4840e69ae172ec1e9e09b4/voices/lr9R9XywXNmRjqlQKkgF/bq5EBsczGKOr1mkoLwDW.mp3) |

Refresh an already-open Voice Lab tab to load the updated catalog. The [machine-readable evidence](VOICE_CATALOG_RECHECK_2026-09-06.json) records the exact additions and preview checks.
