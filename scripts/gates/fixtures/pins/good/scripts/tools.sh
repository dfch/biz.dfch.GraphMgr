#!/usr/bin/env bash
# Example for test-gates (check-pins): text pins equal to versions.env, an
# image with a digest.
uvx --from "biz-dfch-specmgr[mcp]==0.40.0" specmgr lint
uvx "reuse[charset-normalizer]==6.3.0" lint
uvx zizmor==1.33.1 --offline .github
docker run --rm "alpine/git:2.47.2@sha256:1111111111111111111111111111111111111111111111111111111111111111" version
