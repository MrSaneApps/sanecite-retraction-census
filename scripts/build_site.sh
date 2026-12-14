#!/bin/bash
# Build the static census site (site/index.html) from README.md. Run from the repo root; needs pandoc.
# Relative links point at the files on GitHub so the page works on its own.
set -e
B=https://github.com/MrSaneApps/sanecite-retraction-census/blob/main
pandoc README.md -f gfm -t html5 -s --metadata pagetitle="SaneCite retraction census" \
  -c https://cdn.jsdelivr.net/npm/water.css@2/out/light.css --include-after-body=site/footer.html -o site/index.html
python3 - "$B" <<'P'
import re,sys
b=sys.argv[1]; p='site/index.html'; t=open(p).read()
raw=b.replace('github.com','raw.githubusercontent.com').replace('/blob/','/')
t=re.sub(r'src="(?!https?:|data:)([^"]+)"', lambda m: f'src="{raw}/{m.group(1)}"', t)
t=re.sub(r'href="(?!https?:|#|mailto:)([^"]+)"', lambda m: f'href="{b}/{m.group(1)}"', t)
open(p,'w').write(t)
P
