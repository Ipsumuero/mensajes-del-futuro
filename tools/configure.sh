#!/bin/sh
# Fills in your names in every file. Run once, before the first push:
#   sh tools/configure.sh <your-github-user>
# Optional variables:
#   REPO=mensajes-del-futuro                        repository name
#   SITE_URL=https://mensajes-del-futuro.pages.dev  public site address (no trailing slash)
#   HF_DATASET=<user>/mensajes-del-futuro           Hugging Face dataset id
set -eu
OWNER="${1:?usage: sh tools/configure.sh <github-user>}"
REPO="${REPO:-mensajes-del-futuro}"
SITE_URL="${SITE_URL:-https://$REPO.pages.dev}"
HF_DATASET="${HF_DATASET:-$OWNER/$REPO}"

grep -rlI --exclude-dir=.git --exclude-dir=_site --exclude=configure.sh \
  -e __OWNER__ -e __REPO__ -e __SITE_URL__ -e __HF_DATASET__ . |
while IFS= read -r f; do
  sed -i.bak -e "s#__OWNER__#$OWNER#g" -e "s#__REPO__#$REPO#g" \
             -e "s#__SITE_URL__#$SITE_URL#g" -e "s#__HF_DATASET__#$HF_DATASET#g" "$f"
  rm -f "$f.bak"
  echo "configured $f"
done
echo
echo "owner=$OWNER repo=$REPO site=$SITE_URL hf=$HF_DATASET"
