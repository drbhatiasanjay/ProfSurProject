# Integrated dependency image

Build the integrated dependency image locally or run the **Unified dependency image** verification workflow. Neither entry point needs a deployment identity.

```shell
python scripts/build_unified_base.py --output ../base-proof
```

BuildKit can schedule the Debian packages, Python wheels and model artifacts independently. The pinned builder-only uv executable downloads wheels concurrently, and the model stage fetches its files concurrently. The proof directory records the build log and timings, the image ID, the hashes of the build inputs, and network-disabled checks for the ProfSur tokenizer and Docling extraction on digital and image-only PDFs. The image supports Linux amd64 and uses a digest-pinned Python parent, CPU Torch and a hash-locked dependency set.

Refresh the Linux wheel lock when changing the dependency inputs. Review and commit the regenerated file.

```shell
uv pip compile config/unified-base/requirements.in --python-version 3.11 \
  --python-platform x86_64-manylinux_2_28 --generate-hashes --no-build \
  --no-annotate --no-header --output-file config/unified-base/requirements.lock
```

For a model refresh, update the approved source revisions and file hashes in `models.json`, and rerun the offline smoke. The downloader verifies the uncompressed file hashes. Its cache contains public dependency artifacts. The build context contains no application or database files.

Use `--model-seed /path/to/unpacked-public-model-files` to reuse a known model directory on an empty builder. The download stage verifies each seeded file against the same manifest and fetches missing files from the pinned sources. The seed is mounted for verification and never copied wholesale into the image.

When a maintainer approves publishing the base, publish that tested artifact and set `UNIFIED_BASE_IMAGE` to its registry digest. The integrated release checks the dependency lock and model manifest against that image before copying either app. Older bases without these inputs fail the check. Routine app builds use offline Docker build commands and copy the version receipt last.

For a manual rehearsal, pass the same three build arguments the integrated workflow uses with the staged bundle.

```bash
lock_sha="$(sha256sum config/unified-base/requirements.lock | cut -d ' ' -f 1)"
models_sha="$(sha256sum config/unified-base/models.json | cut -d ' ' -f 1)"
docker build --platform linux/amd64 --network none --progress plain \
  --build-arg "BASE_IMAGE=$BASE_IMAGE" --build-arg "UNIFIED_LOCK_SHA256=$lock_sha" \
  --build-arg "UNIFIED_MODELS_SHA256=$models_sha" -t "$tag" "$stage_dir"
```

Keep the protected workflow's storage, staging, Docker build and image push timings with the signed-in receipt. Compare repeat runs on the same builder and separate base transfer from assembly. Retain the prior approved release digest and receipt for rollback.
