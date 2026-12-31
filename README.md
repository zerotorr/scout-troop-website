# Scout Troop Website & Scout Portal

Public website, leader portal, and Scout advancement portal built for a Scouts BSA troop, built with Grok Build / Grok Bot.

> **Sanitized Public Copy:** This is a de-branded public copy. All real Scout/adult names, rosters, advancement backups, payment records, uploaded my.Scouting/Scoutbook exports, secrets, contact info, host details, unit numbers, unit domains, and local place names have been removed or replaced with placeholders (the troop is shown as "Troop 456" in "Anytown"). Badge and icon images are generic placeholders.

## Structure
- `t456-site/` — Python web app + Dockerfile serving the public site, calendar, and leader reports.
- `t456-scouts/` — Python Scout Portal + PWA assets + `build_data.py`, with synthetic sample JSON data under `t456-scouts/sample_data/`.

## Running Locally with Sample Data
```bash
cp -r t456-scouts/sample_data t456-scouts/data
docker build -t troop-scouts ./t456-scouts
docker run -p 8502:8502 troop-scouts

docker build -t troop-site ./t456-site
docker run -p 8080:8080 troop-site
```

## License
MIT
