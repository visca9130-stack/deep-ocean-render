# deep-ocean-render (public)

Render machinery only. No scripts, pictures, sound or videos are stored here.

- Jobs start only from the repo owner, with a sealed (encrypted) ticket.
- Each machine reads the private project with a read-only key, works in its own temporary space, and is wiped by GitHub when the job ends.
- Everything a job saves is encrypted (pieces with a shared machine key, finished outputs with the owner's public key `video_public.pem`) and expires after 1 day; `burn.yml` deletes runs on demand and sweeps anything older than 24 hours every hour.

Workflows: `prep.yml` (narration, media, music, timeline), `render.yml` (up to 19 picture machines + 1 sound machine, then join), `burn.yml`.
