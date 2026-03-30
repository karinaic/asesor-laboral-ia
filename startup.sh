#!/bin/bash

echo "Descargando normativa laboral..."
mkdir -p data/docs

# Estatuto de los Trabajadores
if [ ! -f "data/docs/estatuto_trabajadores.pdf" ]; then
    curl -L "https://www.boe.es/buscar/pdf/2015/BOE-A-2015-11430-consolidado.pdf" \
         -o data/docs/estatuto_trabajadores.pdf
    echo "Estatuto descargado."
fi

# Ley de Prevención de Riesgos Laborales
if [ ! -f "data/docs/ley_prevencion_riesgos.pdf" ]; then
    curl -L "https://www.boe.es/buscar/pdf/1995/BOE-A-1995-24292-consolidado.pdf" \
         -o data/docs/ley_prevencion_riesgos.pdf
    echo "Ley PRL descargada."
fi

# Ley Reguladora de la Jurisdicción Social
if [ ! -f "data/docs/ley_jurisdiccion_social.pdf" ]; then
    curl -L "https://www.boe.es/buscar/pdf/2011/BOE-A-2011-15936-consolidado.pdf" \
         -o data/docs/ley_jurisdiccion_social.pdf
    echo "Ley Jurisdicción Social descargada."
fi

if [ ! -d "data/chroma_db" ] || [ -z "$(ls -A data/chroma_db)" ]; then
    echo "Indexando normativa..."
    uv run python -m rag.ingest
    echo "Indexacion completada."
fi

echo "Arrancando aplicacion..."
uv run streamlit run app.py \
    --server.port=7860 \
    --server.address=0.0.0.0 \
    --server.headless=true