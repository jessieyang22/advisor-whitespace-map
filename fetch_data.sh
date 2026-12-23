#!/bin/sh
# Downloads the three public inputs into data/raw/ (about 270 MB unzipped).
set -e
mkdir -p data/raw && cd data/raw
curl -sSL -o 22zpallagi.csv https://www.irs.gov/pub/irs-soi/22zpallagi.csv
curl -sSL -A "advisor-whitespace-map research script" -o ia120126.zip \
  https://www.sec.gov/files/investment/data/other/information-about-registered-investment-advisers-exempt-reporting-advisers/ia120126.zip
unzip -o ia120126.zip
curl -sSL -o gaz.zip https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2023_Gazetteer/2023_Gaz_zcta_national.zip
unzip -o gaz.zip
