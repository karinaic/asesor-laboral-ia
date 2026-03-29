#!/bin/bash

echo "Descargando normativa laboral..."
mkdir -p data/docs

if [ ! -f "data/docs/estatuto_trabajadores.pdf" ]; then
    curl -L "https://www.boe.es/buscar/pdf/2015/BOE-A-2015-11430-consolidado.pdf" \
         -o data/docs/estatuto_trabajadores.pdf
    echo "Estatuto descargado."
fi

if [ ! -d "data/chroma_db" ] || [ -z "$(ls -A data/chroma_db)" ]; then
    echo "Indexando normativa..."
    uv run python -m rag.ingest
    echo "Indexación completada."
fi

echo "Arrancando aplicación..."
uv run streamlit run app.py \
    --server.port=7860 \
    --server.address=0.0.0.0 \
    --server.headless=true