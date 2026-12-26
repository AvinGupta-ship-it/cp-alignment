#!/usr/bin/env bash
# Compile AERMOD, AERMET and BPIP-PRIME from EPA's Fortran sources (raw store, DS-42) with
# gfortran, following the compile order of EPA's gfortran build scripts. Binaries are written
# to build/models/ (not tracked).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
RAW="$ROOT/data/raw/models"
OUT="$ROOT/build/models"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$OUT"

FLAGS="-O2 -fbounds-check"

mkdir -p "$WORK/aermod" && cd "$WORK/aermod"
unzip -q -j "$RAW/aermod/aermod_source.zip"
for f in modules grsm aermod setup coset soset reset meset ouset inpsum metext iblval siggrid \
  tempgrid windgrid calc1 calc2 prise arise prime sigmas pitarea uninam output evset evcalc \
  evoutput rline bline; do
  gfortran -c $FLAGS "$f.f"
done
gfortran -o "$OUT/aermod" -O2 modules.o grsm.o aermod.o setup.o coset.o soset.o reset.o \
  meset.o ouset.o inpsum.o metext.o iblval.o siggrid.o tempgrid.o windgrid.o calc1.o calc2.o \
  prise.o arise.o prime.o sigmas.o pitarea.o uninam.o output.o evset.o evcalc.o evoutput.o \
  rline.o bline.o

mkdir -p "$WORK/aermet" && cd "$WORK/aermet"
unzip -q -j "$RAW/aermet/aermet_source.zip"
for f in mod_file_units mod_main1 mod_upperair mod_surface mod_onsite mod_pbl mod_read_input \
  mod_reports mod_misc aermet; do
  gfortran -c -O2 -std=f2008 -ffree-form "$f.f90"
done
gfortran -o "$OUT/aermet" -O2 mod_file_units.o mod_main1.o mod_upperair.o mod_surface.o \
  mod_onsite.o mod_pbl.o mod_read_input.o mod_reports.o mod_misc.o aermet.o

mkdir -p "$WORK/bpip" && cd "$WORK/bpip"
unzip -q -j "$RAW/bpipprm/bpipprime.zip" Bpipprm.for
# The distributed source has DOS line ends and a trailing end-of-file character.
tr -d '\r\032' < Bpipprm.for > bpipprm.f
gfortran -O2 -std=legacy -o "$OUT/bpipprm" bpipprm.f

ls -l "$OUT"
