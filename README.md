# Alquiler Finder - Buenos Aires 🏠🔍

Este proyecto es un buscador de alquileres inteligentes para CABA. No solo busca precios, sino que analiza la **Calidad de Vida** cruzando datos de transporte y espacios verdes.

## � Funcionalidades Principales

1.  **Scraping Multi-Portal**: Busca en Zonaprop, Argenprop y Cabaprop.
2.  **Dashboard Interactivo**: Visualización de datos con Streamlit.
3.  **KPIs de Calidad de Vida**:
    *   🚦 **Semáforo**: Verde si tenés un parque a <400m.
    *   🚇 **Conectividad**: Distancia real al subte.
    *   💰 **Costo**: Análisis de precio promedio por zona.
4.  **Mapas de Calor**: Para identificar zonas exclusivas vs. accesibles.

## 🚀 Instalación y Uso Rápido

Solo necesitás tener Python instalado.

1.  Dale doble click a:
    ```
    start_app.bat
    ```
    *(Esto instalará las dependencias y abrirá el navegador automáticamente)*.

2.  O manualmente desde la terminal:
    ```bash
    pip install -r dashboard/requirements.txt
    python -m streamlit run dashboard/app.py
    ```

## 📂 Estructura del Proyecto

*   `dashboard/`: Código de la interfaz visual (Streamlit).
*   `scripts/`: Los robots scrapers (`1.url_builder.py`, `3.main.py`, etc).
*   `data/`: Donde se guardan los resultados (CSVs y Excel).
*   `shapes/`: Archivos geoespaciales (mapas de subtes, barrios, etc).

## ⚠️ Nota sobre Mapas

Si los datos scrapeados no tienen coordenadas reales, el sistema activará automáticamente un **Modo Demo**, generando ubicaciones aproximadas para que puedas visualizar los gráficos y mapas correctamente.

---
*Desarrollado con Python + Streamlit + Folium*
