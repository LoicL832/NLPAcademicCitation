# Extraction code for TD 2

| File | Part of the TD |
|---|---|
| `rebel.py` | 2: triplets with REBEL, with the block each one comes from |
| `spotlight.py` | 3: links to DBpedia, with a JSON cache |
| `graph.py` | 4: RDF graph |
| `scoring.py` | 5: scores against the gold set |

## Start Spotlight on your machine

The public API and DBpedia's download server were both unreachable on 14 December 2026, so we run Spotlight in Docker with an archived copy of the official English model (version 2021.12.01). It uses about 10 GB of RAM.

1. Download the model (2.3 GB) as `en.tar.gz`. The archive is unstable: if the download stops, run the command again and it resumes.

   ```
   curl -L --fail -C - -o en.tar.gz "https://web.archive.org/web/20250121034802id_/https://downloads.dbpedia.org/repo/dbpedia/spotlight/spotlight-model/2021.12.01/spotlight-model_lang%3Den.tar.gz"
   ```

2. Check it with `sha256sum en.tar.gz` (PowerShell: `Get-FileHash en.tar.gz`). DBpedia publishes this value:

   `d539670fc42ea4201453bc9d0dd9ef0e1e5e56bc168357ec199c9845b56bf473`

3. Put it in a Docker volume and start the server. From PowerShell, Linux or macOS, in the folder of `en.tar.gz`:

   ```
   docker volume create spotlight-model
   docker run --rm -v spotlight-model:/models -v "${PWD}:/in:ro" alpine tar -xzf /in/en.tar.gz -C /models
   docker run -d --name dbpedia-spotlight.en -v spotlight-model:/opt/spotlight/models -p 127.0.0.1:2222:80 dbpedia/dbpedia-spotlight spotlight.sh en
   ```

The server takes a few minutes to load. Afterwards, `docker stop dbpedia-spotlight.en` and `docker start dbpedia-spotlight.en` are enough.

## Tests

From `lab2`:

```
python -m pytest tests
python tests/smoke_test.py
```

The first uses invented examples and needs neither model. The second runs the real REBEL and Spotlight on a sentence about the Eiffel Tower.
