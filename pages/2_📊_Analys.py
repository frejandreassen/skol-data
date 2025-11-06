import streamlit as st
import pandas as pd
import sqlite3
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
from dataclasses import dataclass
from typing import Dict, List, Tuple
import math

st.set_page_config(page_title="Skolanalys", page_icon="📊", layout="wide")

@st.cache_resource
def get_connection():
    return sqlite3.connect('skol_data.db', check_same_thread=False)

@st.cache_data
def load_data():
    conn = get_connection()
    
    data_query = """
        SELECT 
            e.school_name,
            e.school_year,
            e.grade,
            e.student_count,
            s.latitude,
            s.longitude,
            s.ownership,
            s.id as school_id
        FROM elevprognos e
        LEFT JOIN schools s ON e.school_id = s.id
        WHERE s.latitude IS NOT NULL
        ORDER BY e.school_name, e.grade_numeric
    """
    data_df = pd.read_sql_query(data_query, conn)
    return data_df

def calculate_parallel_classes(student_count, grade):
    """Calculate number of parallel classes needed based on student count"""
    if student_count == 0:
        return 0, 0
    
    # Maximum 32 students per class, ideal 23-28
    max_class_size = 32
    ideal_class_size = 25
    
    # Calculate minimum number of classes needed
    min_classes = math.ceil(student_count / max_class_size)
    
    # Calculate class size with this number of classes
    actual_class_size = student_count / min_classes if min_classes > 0 else 0
    
    return min_classes, round(actual_class_size, 1)

def analyze_school_classes(school_data):
    """Analyze class sizes and parallel classes for a school"""
    analysis = []
    
    for _, row in school_data.iterrows():
        grade = row['grade']
        students = row['student_count']
        
        if students > 0:
            parallels, class_size = calculate_parallel_classes(students, grade)
            
            # Determine if class size is optimal
            if 23 <= class_size <= 28:
                status = "✅ Optimal"
                color = "green"
            elif 20 <= class_size < 23 or 28 < class_size <= 32:
                status = "⚠️ Acceptabel"
                color = "orange"
            else:
                status = "❌ Problematisk"
                color = "red"
            
            analysis.append({
                'Årskurs': grade,
                'Antal elever': students,
                'Parallellklasser': parallels,
                'Klasstorlek': class_size,
                'Status': status,
                'color': color
            })
    
    return pd.DataFrame(analysis)

def create_class_size_chart(analysis_df):
    """Create a bar chart showing class sizes by grade"""
    fig = px.bar(
        analysis_df,
        x='Årskurs',
        y='Klasstorlek',
        color='color',
        color_discrete_map={'green': '#28a745', 'orange': '#ffc107', 'red': '#dc3545'},
        title='Klasstorlek per årskurs',
        labels={'Klasstorlek': 'Elever per klass'},
        hover_data=['Antal elever', 'Parallellklasser']
    )
    
    # Add ideal range lines
    fig.add_hline(y=23, line_dash="dash", line_color="gray", annotation_text="Min ideal (23)")
    fig.add_hline(y=28, line_dash="dash", line_color="gray", annotation_text="Max ideal (28)")
    fig.add_hline(y=32, line_dash="solid", line_color="red", annotation_text="Max tillåtet (32)")
    
    fig.update_layout(showlegend=False, height=400)
    return fig

st.title("📊 Skolanalys - Klasstorlekar och paralleller")

# Load data
data_df = load_data()

# Sidebar controls
with st.sidebar:
    st.header("Inställningar")
    
    # Year selection
    available_years = sorted(data_df['school_year'].unique())
    selected_year = st.selectbox(
        "Välj läsår",
        options=available_years,
        index=0
    )
    
    # School filter
    year_data = data_df[data_df['school_year'] == selected_year]
    
    ownership_filter = st.multiselect(
        "Filtrera på typ",
        options=['kommunal', 'privat', 'kommunal_anpassad'],
        default=['kommunal'],
        format_func=lambda x: x.replace('_', ' ').capitalize()
    )
    
    filtered_data = year_data[year_data['ownership'].isin(ownership_filter)]
    
    school_list = sorted(filtered_data['school_name'].unique())
    
    st.divider()
    
    # Analysis mode
    analysis_mode = st.radio(
        "Analysläge",
        ["Enskild skola", "Jämför skolor", "Översikt alla"]
    )

# Main content
if analysis_mode == "Enskild skola":
    st.subheader("Detaljerad analys per skola")
    
    selected_school = st.selectbox(
        "Välj skola",
        options=school_list
    )
    
    if selected_school:
        school_data = filtered_data[filtered_data['school_name'] == selected_school]
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.markdown(f"### {selected_school}")
            
            # Analyze classes
            analysis_df = analyze_school_classes(school_data)
            
            if not analysis_df.empty:
                # Display chart
                fig = create_class_size_chart(analysis_df)
                st.plotly_chart(fig, use_container_width=True)
                
                # Display detailed table
                st.subheader("Detaljerad klassanalys")
                display_df = analysis_df[['Årskurs', 'Antal elever', 'Parallellklasser', 'Klasstorlek', 'Status']]
                st.dataframe(
                    display_df,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "Klasstorlek": st.column_config.NumberColumn(
                            "Elever/klass",
                            format="%.1f"
                        )
                    }
                )
        
        with col2:
            st.metric("Totalt antal elever", school_data['student_count'].sum())
            
            # Summary statistics
            if not analysis_df.empty:
                avg_class_size = analysis_df['Klasstorlek'].mean()
                total_classes = analysis_df['Parallellklasser'].sum()
                
                st.metric("Genomsnittlig klasstorlek", f"{avg_class_size:.1f}")
                st.metric("Totalt antal klasser", int(total_classes))
                
                # Check for issues
                problematic = analysis_df[analysis_df['Status'] == '❌ Problematisk']
                if not problematic.empty:
                    st.error(f"⚠️ {len(problematic)} årskurser har problematisk klasstorlek")
                    for _, row in problematic.iterrows():
                        st.write(f"- {row['Årskurs']}: {row['Klasstorlek']:.1f} elever/klass")

elif analysis_mode == "Jämför skolor":
    st.subheader("Jämförelse mellan skolor")
    
    selected_schools = st.multiselect(
        "Välj skolor att jämföra",
        options=school_list,
        default=school_list[:3] if len(school_list) >= 3 else school_list
    )
    
    if selected_schools:
        comparison_data = []
        
        for school in selected_schools:
            school_data = filtered_data[filtered_data['school_name'] == school]
            analysis_df = analyze_school_classes(school_data)
            
            if not analysis_df.empty:
                comparison_data.append({
                    'Skola': school,
                    'Totalt elever': school_data['student_count'].sum(),
                    'Antal klasser': int(analysis_df['Parallellklasser'].sum()),
                    'Snitt klasstorlek': round(analysis_df['Klasstorlek'].mean(), 1),
                    'Min klasstorlek': round(analysis_df['Klasstorlek'].min(), 1),
                    'Max klasstorlek': round(analysis_df['Klasstorlek'].max(), 1),
                    'Problematiska klasser': len(analysis_df[analysis_df['Status'] == '❌ Problematisk'])
                })
        
        if comparison_data:
            comparison_df = pd.DataFrame(comparison_data)
            
            # Display comparison table
            st.dataframe(
                comparison_df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Snitt klasstorlek": st.column_config.NumberColumn(format="%.1f"),
                    "Min klasstorlek": st.column_config.NumberColumn(format="%.1f"),
                    "Max klasstorlek": st.column_config.NumberColumn(format="%.1f")
                }
            )
            
            # Visualization
            col1, col2 = st.columns(2)
            
            with col1:
                fig = px.bar(
                    comparison_df,
                    x='Skola',
                    y='Snitt klasstorlek',
                    title='Genomsnittlig klasstorlek',
                    color='Snitt klasstorlek',
                    color_continuous_scale=['green', 'yellow', 'red'],
                    range_color=[20, 32]
                )
                fig.add_hline(y=25.5, line_dash="dash", line_color="gray", annotation_text="Ideal (25.5)")
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                fig = px.bar(
                    comparison_df,
                    x='Skola',
                    y='Problematiska klasser',
                    title='Antal problematiska klasser',
                    color='Problematiska klasser',
                    color_continuous_scale=['green', 'yellow', 'red']
                )
                st.plotly_chart(fig, use_container_width=True)

else:  # Översikt alla
    st.subheader("Översikt alla skolor")
    
    overview_data = []
    
    for school in school_list:
        school_data = filtered_data[filtered_data['school_name'] == school]
        analysis_df = analyze_school_classes(school_data)
        
        if not analysis_df.empty:
            # Calculate percentage of optimal classes
            optimal = len(analysis_df[analysis_df['Status'] == '✅ Optimal'])
            acceptable = len(analysis_df[analysis_df['Status'] == '⚠️ Acceptabel'])
            problematic = len(analysis_df[analysis_df['Status'] == '❌ Problematisk'])
            total = len(analysis_df)
            
            overview_data.append({
                'Skola': school,
                'Elever': school_data['student_count'].sum(),
                'Klasser': int(analysis_df['Parallellklasser'].sum()),
                'Snitt klass': round(analysis_df['Klasstorlek'].mean(), 1),
                'Optimal %': round(optimal / total * 100, 0) if total > 0 else 0,
                'Acceptabel %': round(acceptable / total * 100, 0) if total > 0 else 0,
                'Problem %': round(problematic / total * 100, 0) if total > 0 else 0
            })
    
    if overview_data:
        overview_df = pd.DataFrame(overview_data)
        overview_df = overview_df.sort_values('Snitt klass')
        
        # Display metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Antal skolor", len(overview_df))
        with col2:
            st.metric("Totalt elever", f"{overview_df['Elever'].sum():,}")
        with col3:
            st.metric("Totalt klasser", overview_df['Klasser'].sum())
        with col4:
            avg_class = overview_df['Elever'].sum() / overview_df['Klasser'].sum()
            st.metric("Snitt alla klasser", f"{avg_class:.1f}")
        
        # Heatmap of class status
        st.subheader("Klasstorleksstatus per skola")
        
        # Prepare data for heatmap
        heatmap_data = overview_df[['Skola', 'Optimal %', 'Acceptabel %', 'Problem %']].set_index('Skola')
        
        fig = px.imshow(
            heatmap_data.T,
            labels=dict(x="Skola", y="Status", color="Procent"),
            y=['Optimal', 'Acceptabel', 'Problem'],
            color_continuous_scale=['red', 'yellow', 'green'],
            aspect="auto"
        )
        fig.update_xaxes(tickangle=45)
        st.plotly_chart(fig, use_container_width=True)
        
        # Detailed table
        st.subheader("Detaljerad tabell")
        st.dataframe(
            overview_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Snitt klass": st.column_config.NumberColumn(format="%.1f"),
                "Optimal %": st.column_config.ProgressColumn(
                    "Optimal %",
                    min_value=0,
                    max_value=100,
                    format="%.0f%%"
                ),
                "Acceptabel %": st.column_config.ProgressColumn(
                    "Acceptabel %", 
                    min_value=0,
                    max_value=100,
                    format="%.0f%%"
                ),
                "Problem %": st.column_config.ProgressColumn(
                    "Problem %",
                    min_value=0, 
                    max_value=100,
                    format="%.0f%%"
                )
            }
        )
        
        # Recommendations
        st.subheader("Rekommendationer")
        
        problems = overview_df[overview_df['Problem %'] > 0].sort_values('Problem %', ascending=False)
        if not problems.empty:
            st.warning(f"**{len(problems)} skolor har problematiska klasstorlekar:**")
            for _, row in problems.head(5).iterrows():
                st.write(f"- **{row['Skola']}**: {row['Problem %']:.0f}% problematiska klasser (snitt {row['Snitt klass']:.1f} elever/klass)")