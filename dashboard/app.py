
import streamlit as st
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point
import os
import plotly.express as px
import folium
from streamlit_folium import st_folium
import numpy as np

st.set_page_config(page_title="Alquiler Finder - Buenos Aires", layout="wide", page_icon="🏠")

st.title("🏠 Alquiler Finder - Dashboard de Calidad de Vida")

# --- Constants ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Data is in ../data/
DATA_DIR = os.path.join(os.path.dirname(BASE_DIR), "data")
# Shapes are in ../shapes/
SHAPES_DIR = os.path.join(os.path.dirname(BASE_DIR), "shapes")

# --- Data Loading ---
@st.cache_data
def load_data():
    all_data = []

    if not os.path.exists(DATA_DIR):
        st.error(f"Directory not found: {DATA_DIR}")
        return pd.DataFrame()

    # Prioritize the enriched file if it exists
    metrics_file = os.path.join(DATA_DIR, "departamentos_con_metricas.xlsx")
    if os.path.exists(metrics_file):
        try:
            return pd.read_excel(metrics_file)
        except Exception as e:
            st.warning(f"Error reading metrics file: {e}")

    # Fallback to standard files
    for root, dirs, files in os.walk(DATA_DIR):
        for file in files:
            file_path = os.path.join(root, file)
            # Skip the metrics file to avoid duplication if we're here (though we prioritized it above)
            if file == "departamentos_con_metricas.xlsx":
                continue
                
            df_temp = None
            try:
                if file.endswith(".csv"):
                    df_temp = pd.read_csv(file_path, sep=';', encoding='utf-8-sig')
                elif file.endswith((".xlsx", ".xls")):
                    df_temp = pd.read_excel(file_path)
                
                if df_temp is not None:
                    df_temp['source_file'] = file
                    if 'Precio' in df_temp.columns:
                         df_temp['Precio'] = pd.to_numeric(df_temp['Precio'], errors='coerce')
                    all_data.append(df_temp)
            except Exception as e:
                # st.warning(f"Error reading {file}: {e}")
                pass
                    
    if not all_data:
        return pd.DataFrame()
        
    master_df = pd.concat(all_data, ignore_index=True)

    # Standardize columns
    if 'Latitud' in master_df.columns: master_df.rename(columns={'Latitud': 'latitude'}, inplace=True)
    if 'Longitud' in master_df.columns: master_df.rename(columns={'Longitud': 'longitude'}, inplace=True)
    if 'lat' in master_df.columns: master_df.rename(columns={'lat': 'latitude'}, inplace=True)
    if 'lon' in master_df.columns: master_df.rename(columns={'lon': 'longitude'}, inplace=True)

    # Deduplicate by URL
    if 'URL' in master_df.columns:
        master_df = master_df.drop_duplicates(subset=['URL'], keep='last')

    return master_df

@st.cache_data
def calculate_metrics_if_missing(df):
    # Check if we need to calculate metrics
    needed_cols = ['distancia_m_subte', 'distancia_m_parque']
    if all(col in df.columns for col in needed_cols):
        return df

    # Load shapes for calculation
    try:
        subte_path = os.path.join(SHAPES_DIR, "estaciones_de_subte.geojson")
        parque_path = os.path.join(SHAPES_DIR, "espacio_verde_publico.geojson")
        
        if not os.path.exists(subte_path) or not os.path.exists(parque_path):
            return df
            
        gdf_subte = gpd.read_file(subte_path)
        gdf_parque = gpd.read_file(parque_path)
        
        # Filter only relevant parks
        gdf_parque = gdf_parque[gdf_parque['clasificac'].isin(['PARQUE', 'JARDÍN BOTANICO', 'PLAZA'])]

        # Ensure we have coordinates
        if 'latitude' not in df.columns or 'longitude' not in df.columns:
            return df
            
        valid_rows = df.dropna(subset=['latitude', 'longitude'])
        
        # Simple Euclidean distance calculation (approximation for speed)
        # 1 degree lat ~= 111km. 
        # dist = sqrt((x2-x1)^2 + (y2-y1)^2) * 111000 (roughly, close enough for relative comparison)
        
        def get_min_dist(row, target_gdf):
            # Calculate distance to all points in target_gdf
            # Using simple numpy broadcasting for speed
            # target_gdf geometry centroid
            target_points = target_gdf.geometry.centroid
            # Get coords
            target_x = target_points.x.values
            target_y = target_points.y.values
            
            dists = np.sqrt((target_x - row['longitude'])**2 + (target_y - row['latitude'])**2)
            return np.min(dists) * 100000 # Approximation to meters (deg -> meters)

        # Only calculate for a subset to avoid timeout if dataset is huge, or show progress?
        # Let's do it for all if < 2000 rows
        if len(valid_rows) < 3000:
             # This is slow in pandas apply, but okay for MVP demo
             # Vectorized approach would be better but requires cKDTree or similar
             from scipy.spatial import cKDTree
             
             dept_coords = np.array(list(zip(valid_rows['longitude'], valid_rows['latitude'])))

             # Tree for Subte
             subte_coords = np.array(list(zip(gdf_subte.geometry.x, gdf_subte.geometry.y)))
             if len(subte_coords) > 0 and len(dept_coords) > 0:
                 subte_tree = cKDTree(subte_coords)
                 dist_subte, _ = subte_tree.query(dept_coords, k=1)
                 df.loc[valid_rows.index, 'distancia_m_subte'] = dist_subte * 100000
             
             # Tree for Park (centroids)
             parque_coords = np.array(list(zip(gdf_parque.geometry.centroid.x, gdf_parque.geometry.centroid.y)))
             if len(parque_coords) > 0 and len(dept_coords) > 0:
                 parque_tree = cKDTree(parque_coords)
                 dist_parque, _ = parque_tree.query(dept_coords, k=1)
                 df.loc[valid_rows.index, 'distancia_m_parque'] = dist_parque * 100000
             
    except Exception as e:
        st.error(f"Error calculating metrics on the fly: {e}")
        
    return df

df = load_data()

if df.empty:
    st.info("No data found. Please run the scrapers to populate the data folder.")
else:
    # Cleanup / Calculations
    df = calculate_metrics_if_missing(df)

    # --- DEMO DATA GENERATOR ---
    # If we have rows but no coordinates (or very few), generate fake ones for demo
    valid_coords_count = df[['latitude', 'longitude']].dropna().shape[0] if 'latitude' in df.columns else 0
    
    if valid_coords_count < 5 and not df.empty:
        st.warning("⚠️ **AVISO:** No se encontraron coordenadas reales en los datos. Se han generado **COORDENADAS ALEATORIAS** para demostrar la funcionalidad del dashboard.")
        
        # Buenos Aires Bounding Box (approx)
        lat_min, lat_max = -34.65, -34.55
        lon_min, lon_max = -58.50, -58.35
        
        # Generate random coords
        import numpy as np
        # Use a fixed seed for consistency during refresh
        np.random.seed(42)
        
        # Create columns if they don't exist
        if 'latitude' not in df.columns: df['latitude'] = np.nan
        if 'longitude' not in df.columns: df['longitude'] = np.nan
        
        # Fill NaNs
        mask = df['latitude'].isna() | df['longitude'].isna()
        n_missing = mask.sum()
        
        if n_missing > 0:
            df.loc[mask, 'latitude'] = np.random.uniform(lat_min, lat_max, n_missing)
            df.loc[mask, 'longitude'] = np.random.uniform(lon_min, lon_max, n_missing)
            
            # Re-run metrics calculation with the new fake coords
            df = calculate_metrics_if_missing(df)

    # --- Sidebar Filters ---
    st.sidebar.header("🔍 Filtros de Búsqueda")
    
    # Neighborhood Filter
    if 'Barrio' in df.columns:
        neighborhoods = sorted(df['Barrio'].dropna().unique().astype(str))
        selected_neighborhoods = st.sidebar.multiselect("Barrio", neighborhoods)
    else:
        selected_neighborhoods = []

    # Price Filter
    if 'Precio' in df.columns:
        min_p = int(df['Precio'].min()) if not df['Precio'].isnull().all() else 0
        max_p = int(df['Precio'].max()) if not df['Precio'].isnull().all() else 1000000
        price_range = st.sidebar.slider("Rango de Precio ($)", min_p, max_p, (min_p, max_p))
    else:
        price_range = (0, 0)
        
    # Apply Filters
    filtered_df = df.copy()
    if selected_neighborhoods:
        filtered_df = filtered_df[filtered_df['Barrio'].isin(selected_neighborhoods)]
    if 'Precio' in df.columns:
        filtered_df = filtered_df[(filtered_df['Precio'] >= price_range[0]) & (filtered_df['Precio'] <= price_range[1])]

    # --- 1. SÉMAFORO DE CALIDAD DE VIDA (KPIs) ---
    st.subheader("🚦 Semáforo de Calidad de Vida")
    
    kpi1, kpi2, kpi3 = st.columns(3)
    
    # KPI 1: Costo Promedio
    avg_price = filtered_df['Precio'].mean() if 'Precio' in filtered_df.columns and not filtered_df.empty else 0
    kpi1.metric("💰 Costo Promedio", f"${avg_price:,.0f}" if pd.notnull(avg_price) else "$0")
    
    # KPI 2: Acceso a Espacios Verdes
    if 'distancia_m_parque' in filtered_df.columns and not filtered_df['distancia_m_parque'].isnull().all():
        avg_dist_parque = filtered_df['distancia_m_parque'].mean()
        delta_color = "normal"
        lbl = "Acceso a Espacios Verdes"
        if avg_dist_parque < 400:
            delta_color = "normal" 
            lbl = f"🌳 {lbl} (Excelente)"
        elif avg_dist_parque < 800:
            lbl = f"🌲 {lbl} (Bueno)"
        else:
            lbl = f"🌵 {lbl} (Deficiente)"
            
        kpi2.metric(lbl, f"{avg_dist_parque:.0f} m", delta="- mejor" if avg_dist_parque < 400 else "+ peor", delta_color="inverse")
    else:
        kpi2.metric("🌳 Acceso Parques", "N/A")

    # KPI 3: Conectividad (Subte)
    if 'distancia_m_subte' in filtered_df.columns and not filtered_df['distancia_m_subte'].isnull().all():
        avg_dist_subte = filtered_df['distancia_m_subte'].mean()
        lbl_subte = "🚇 Conectividad (Subte)"
        kpi3.metric(lbl_subte, f"{avg_dist_subte:.0f} m", delta="- cerca es mejor", delta_color="inverse")
    else:
        kpi3.metric("🚇 Conectividad", "N/A")

    st.divider()

    # --- 2. GRÁFICO DE DISPERSIÓN: EL PRECIO DE LA MOVILIDAD ---
    st.subheader("📉 El Precio de la Movilidad")
    st.markdown("*Análisis: ¿Cómo afecta la distancia al transporte en el precio del alquiler?*")
    
    if 'distancia_m_subte' in filtered_df.columns and 'Precio' in filtered_df.columns:
        # Remove outliers for better visualization & drop NaNs
        viz_df = filtered_df[
            (filtered_df['Precio'] < filtered_df['Precio'].quantile(0.95)) & 
            (filtered_df['distancia_m_subte'] < 3000)
        ].dropna(subset=['distancia_m_subte', 'Precio'])
        
        if not viz_df.empty:
            fig_scatter = px.scatter(
                viz_df, 
                x="distancia_m_subte", 
                y="Precio", 
                color="Barrio" if 'Barrio' in viz_df.columns else None,
                hover_data=['Titulo', 'URL'],
                labels={"distancia_m_subte": "Distancia al Subte (metros)", "Precio": "Precio Alquiler ($)"},
                title="Relación Distancia Subte vs. Precio"
            )
            st.plotly_chart(fig_scatter, use_container_width=True)
        else:
             st.info("No hay suficientes datos limpios para mostrar el gráfico de dispersión.")
    else:
        st.warning("Faltan datos de distancia al subte o precio para generar este gráfico.")

    st.divider()

    # --- 3. MAPA DE CALOR (HEATMAP) ---
    st.subheader("🔥 Mapa de Calor: Segregación Urbana")
    st.markdown("*Rojo intenso: Zonas de precios altos. Azul/Verde: Zonas más accesibles.*")

    if 'latitude' in filtered_df.columns and 'longitude' in filtered_df.columns:
        # Check for valid data
        valid_geo = filtered_df.dropna(subset=['latitude', 'longitude'])
        
        if not valid_geo.empty:
            # Folium Heatmap
            mean_lat = valid_geo['latitude'].mean()
            mean_lon = valid_geo['longitude'].mean()
            
            # Default to Buenos Aires center if mean is NaN (unlikely with dropna but safely)
            if pd.isna(mean_lat) or pd.isna(mean_lon):
                 map_center = [-34.6037, -58.3816]
            else:
                 map_center = [mean_lat, mean_lon]

            m = folium.Map(location=map_center, zoom_start=13, tiles="CartoDB positron")
            
            from folium.plugins import HeatMap
            
            # Prepare data for heatmap: [lat, lon, weight]
            # Normalize price for weight (0 to 1)
            try:
                max_p_map = valid_geo['Precio'].max()
                # Safe division
                if max_p_map > 0:
                    valid_geo['weight'] = valid_geo['Precio'] / max_p_map
                else:
                    valid_geo['weight'] = 0.5
            except:
                valid_geo['weight'] = 0.5
                
            heat_data = valid_geo[['latitude', 'longitude', 'weight']].dropna().values.tolist()
            
            if heat_data:
                HeatMap(heat_data, radius=15, blur=10, max_zoom=1).add_to(m)
            
            # Add markers for individual properties (Cluster)
            from folium.plugins import MarkerCluster
            marker_cluster = MarkerCluster().add_to(m)
            
            for idx, row in valid_geo.iterrows():
                try:
                    folium.Marker(
                        location=[row['latitude'], row['longitude']],
                        popup=f"{row.get('Titulo', 'Propiedad')} - ${row.get('Precio', '?')}",
                        tooltip=f"${row.get('Precio', '?')}"
                    ).add_to(marker_cluster)
                except Exception:
                    continue

            st_folium(m, width=None, height=500)
        else:
             st.warning("No hay datos geográficos válidos para mostrar el mapa.")
    else:
        st.warning("No hay columnas de coordenadas (latitude/longitude) disponibles.")

    # Data Table at the bottom
    with st.expander("Ver Datos en Tabla Cruda"):
        st.dataframe(filtered_df.drop(columns=['geometry', 'weight'], errors='ignore'))
