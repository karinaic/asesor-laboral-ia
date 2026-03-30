#!/bin/bash

echo "Arrancando Asesor Laboral IA con Pinecone..."

uv run streamlit run app.py \
    --server.port=7860 \
    --server.address=0.0.0.0 \
    --server.headless=true