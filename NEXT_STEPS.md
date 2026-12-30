# Next steps

This file lists what remains after the 64rawlen feature work. It splits items into two groups.

## Group A: independent actions (no user intervention needed)

These can be done now. Alternatives are listed where useful.

### A1. Expose 64rawlen in the site UI (optional)

Status: done. Added the dropdown option, codec support, streaming, and compare table entry. Tests pass.

Scope:
- `site/index.html`: add `<option value="64rawlen">64-bit raw (length-prefixed)</option>`.
- `site/codec-jobs.js`: add `'64rawlen'` to `MODES`, `modeLabel`, `encodeMode`, `decodeMode`, `detectMode`, and stream helpers.
- `site/app.js`: add `'64rawlen'` to the mode loop and comparison table.
- `site/test_pwa.mjs`: add `'64rawlen'` to mode loops and expected labels.

Note: 64rawlen needs a single length word for the whole input. The chunked stream path assumes 64raw blocks only. Treat 64rawlen as a non-streaming mode, or compute the length after the full input is known.

Alternative: leave 64rawlen as a binding-only mode. The bindings and WASM already support it. This keeps the UI simpler and avoids chunked-mode edge cases.

### A2. Sync the `ecc`, `ecc-header`, and `ecc-work` copies

Status: `ecc/` is synced (including the site UI changes). `ecc-header/` and `ecc-work/` are still not synced.

Command (run from the repo root, keeps `.git` and build artifacts untouched):
```
rsync -a --exclude='.git' --exclude='node_modules' --exclude='dist' \
  --exclude='*.o' --exclude='*.a' --exclude='*.so' ecc-main/ ecc/
rsync -a --exclude='.git' --exclude='node_modules' --exclude='dist' \
  --exclude='*.o' --exclude='*.a' --exclude='*.so' ecc-main/ ecc-header/
rsync -a --exclude='.git' --exclude='node_modules' --exclude='dist' \
  --exclude='*.o' --exclude='*.a' --exclude='*.so' ecc-main/ ecc-work/
```

Alternative: keep only `ecc-main/` and `ecc/` (the deploy copy). Delete the other two copies to reduce drift. Do this only after you confirm no tooling depends on them.

### A3. Commit the accumulated changes

Status: all changes are uncommitted.

Commands:
```
git add -A
git commit -m "feat: add 64rawlen mode and simplify code paths"
```

Do not push unless you intend to publish. Pushing triggers the release workflow.

Alternative: create a feature branch and open a pull request instead of committing to the current branch.

## Group B: actions that need your intervention

These need secrets or accounts. Steps and alternatives are listed.

### B1. Publish to npm

Needs: `NPM_TOKEN` secret in the GitHub repository settings.

Steps:
1. Create an npm access token at https://www.npmjs.com/settings/~/tokens (type: Automation).
2. Add it as a repository secret named `NPM_TOKEN`.
3. Push a tag `v*` to trigger `.github/workflows/release.yml`.

Alternatives:
- Trusted publishing (OIDC): remove the token and use `npm publish --provenance` with GitHub OIDC. This avoids long-lived tokens.
- Publish manually from a local machine: `cd bindings/js && node build.js && npm publish --access public`.
- Publish to GitHub Packages instead of the public registry.

### B2. Publish to PyPI

Needs: `PYPI_API_TOKEN` secret in the GitHub repository settings.

Steps:
1. Create an API token at https://pypi.org/manage/account/token/.
2. Add it as a repository secret named `PYPI_API_TOKEN`.
3. Push a tag `v*`.

Alternatives:
- Trusted publishing (OIDC): configure the publisher on PyPI for this GitHub repository and remove the token.
- Publish manually: `python -m build && twine upload dist/*`.
- Publish to TestPyPI first to validate the package.

### B3. Publish browser extensions

Needs: Chrome Web Store and Firefox Add-ons credentials as repository secrets (`CHROME_*`, `FIREFOX_*`).

Steps: see the `extensions` job in `.github/workflows/release.yml`.

Alternative: upload the built zips (`dist/ecc-extension-chrome.zip`, `dist/ecc-extension-firefox.zip`) manually through each store's developer console.

### B4. Rebuild the WASM bundle

The emsdk is not part of the repo. It is installed at `/tmp/emsdk`.

Command:
```
source /tmp/emsdk/emsdk_env.sh
cd bindings/wasm
emcc ...  # see the build script or Makefile in this folder
```

Alternative: skip the rebuild and use the existing packed chunks in `site/wasm/chunks`. The site falls back to pure JavaScript if WASM is missing.

### B5. Deploy the site again

Needs: `CONVEX_DEPLOY_KEY` saved as a project secret in Freebuff (Settings, Project settings, Secrets).

Steps:
1. Make the key in the Convex dashboard (Production deployment, Settings, Deploy Keys).
2. Save it as `CONVEX_DEPLOY_KEY` in Freebuff project secrets.
3. Run `npx convex deploy --yes` from the `ecc/` copy.

Alternatives:
- Use the preview environment first: deploy to preview, verify, then promote to production.
- Host the static `site/` folder on any static host (GitHub Pages, Netlify, Cloudflare Pages) instead of Convex.
  - Done via GitHub Pages: https://puronbo.github.io/ecc-4bit-secded/ (branch `gh-pages`).

## Current status

- All test suites pass: `make test`, `make test-cpp`, Python, JS, Go, extension/PWA, WASM, site PWA.
- JS bundle (`bindings/js/ecc.cjs`) and Python wheel/sdist build successfully.
- Extension zips build successfully.
- Preview URL: https://ecc-web-demo-u98wjf-preview.freebuff.site
- Production URL: https://ecc-web-demo-u98wjf.freebuff.site
- 64rawlen is available in all bindings, WASM, and the site UI dropdown (streaming included).