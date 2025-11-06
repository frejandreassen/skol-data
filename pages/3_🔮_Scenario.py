import streamlit as st
import pandas as pd
import sqlite3
import plotly.graph_objects as go
import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Optional
import math

st.set_page_config(page_title="Scenarioplanering", page_icon="🔮", layout="wide")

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

@dataclass
class School:
    name: str
    latitude: float
    longitude: float
    ownership: str
    students_by_grade: Dict[str, int] = field(default_factory=dict)
    is_open: bool = True
    is_new: bool = False
    
    @property
    def total_students(self):
        return sum(self.students_by_grade.values())
    
    def get_class_analysis(self):
        """Analyze class sizes for this school"""
        analysis = []
        for grade, count in self.students_by_grade.items():
            if count > 0:
                parallels = math.ceil(count / 32)  # Max 32 per class
                class_size = count / parallels
                
                if 23 <= class_size <= 28:
                    status = "Optimal"
                elif 20 <= class_size < 23 or 28 < class_size <= 32:
                    status = "Acceptabel"
                else:
                    status = "Problematisk"
                
                analysis.append({
                    'grade': grade,
                    'students': count,
                    'parallels': parallels,
                    'class_size': class_size,
                    'status': status
                })
        return analysis

class ScenarioState:
    def __init__(self, data_df, selected_year):
        self.original_data = data_df[data_df['school_year'] == selected_year].copy()
        self.schools = self._initialize_schools()
        self.actions = []
        self.year = selected_year
        
    def _initialize_schools(self) -> Dict[str, School]:
        schools = {}
        
        for school_name in self.original_data['school_name'].unique():
            school_data = self.original_data[self.original_data['school_name'] == school_name]
            
            students_by_grade = {}
            for _, row in school_data.iterrows():
                students_by_grade[row['grade']] = row['student_count']
            
            schools[school_name] = School(
                name=school_name,
                latitude=school_data.iloc[0]['latitude'],
                longitude=school_data.iloc[0]['longitude'],
                ownership=school_data.iloc[0]['ownership'],
                students_by_grade=students_by_grade
            )
        return schools
    
    def close_school(self, school_name: str, target_schools: List[str]):
        """Close a school and redistribute students to specific target schools"""
        if school_name not in self.schools or not self.schools[school_name].is_open:
            return False
        
        school = self.schools[school_name]
        
        # Only allow closing kommunal schools
        if school.ownership != 'kommunal':
            return False
        
        total_students = school.total_students
        grades_to_redistribute = school.students_by_grade.copy()
        
        # Mark school as closed
        school.is_open = False
        school.students_by_grade = {}
        
        # Redistribute to target schools
        redistributions = []
        if target_schools and total_students > 0:
            students_per_school = total_students / len(target_schools)
            
            for target_name in target_schools:
                if target_name in self.schools and self.schools[target_name].is_open:
                    target = self.schools[target_name]
                    
                    # Add students proportionally by grade
                    for grade, count in grades_to_redistribute.items():
                        proportion = 1 / len(target_schools)
                        students_to_add = int(count * proportion)
                        
                        if grade not in target.students_by_grade:
                            target.students_by_grade[grade] = 0
                        target.students_by_grade[grade] += students_to_add
                    
                    redistributions.append((target_name, int(students_per_school)))
        
        self.actions.append({
            'type': 'close',
            'school': school_name,
            'students_moved': total_students,
            'redistributions': redistributions
        })
        
        return True
    
    def open_new_school(self, name: str, lat: float, lon: float, initial_grades: Dict[str, int] = None):
        """Open a new school"""
        if name in self.schools:
            return False
        
        self.schools[name] = School(
            name=name,
            latitude=lat,
            longitude=lon,
            ownership='kommunal',
            students_by_grade=initial_grades or {},
            is_open=True,
            is_new=True
        )
        
        self.actions.append({
            'type': 'open',
            'school': name,
            'location': (lat, lon)
        })
        
        return True
    
    def transfer_students(self, from_school: str, to_school: str, grade: str, count: int):
        """Transfer specific students from one school to another"""
        if from_school not in self.schools or to_school not in self.schools:
            return False
        
        source = self.schools[from_school]
        target = self.schools[to_school]
        
        if not source.is_open or not target.is_open:
            return False
        
        # Check if source has enough students
        if grade not in source.students_by_grade or source.students_by_grade[grade] < count:
            return False
        
        # Transfer
        source.students_by_grade[grade] -= count
        if source.students_by_grade[grade] == 0:
            del source.students_by_grade[grade]
        
        if grade not in target.students_by_grade:
            target.students_by_grade[grade] = 0
        target.students_by_grade[grade] += count
        
        self.actions.append({
            'type': 'transfer',
            'from': from_school,
            'to': to_school,
            'grade': grade,
            'count': count
        })
        
        return True
    
    def get_analysis_summary(self):
        """Get summary of class size analysis for all schools"""
        summary = {
            'total_schools': 0,
            'total_students': 0,
            'optimal_classes': 0,
            'acceptable_classes': 0,
            'problematic_classes': 0,
            'schools_with_problems': []
        }
        
        for school in self.schools.values():
            if school.is_open:
                summary['total_schools'] += 1
                summary['total_students'] += school.total_students
                
                analysis = school.get_class_analysis()
                has_problems = False
                
                for item in analysis:
                    if item['status'] == 'Optimal':
                        summary['optimal_classes'] += item['parallels']
                    elif item['status'] == 'Acceptabel':
                        summary['acceptable_classes'] += item['parallels']
                    else:
                        summary['problematic_classes'] += item['parallels']
                        has_problems = True
                
                if has_problems:
                    summary['schools_with_problems'].append(school.name)
        
        return summary

def create_scenario_map(scenario: ScenarioState, selected_school: Optional[str] = None):
    """Create map showing schools with scenario changes"""
    fig = go.Figure()
    
    # Color scheme
    colors = {
        'kommunal': '#1f77b4',
        'privat': '#2ca02c',
        'kommunal_anpassad': '#ff7f0e',
        'new': '#9966ff',
        'closed': '#ff0000',
        'selected': '#ffff00'
    }
    
    # Add open schools
    for school in scenario.schools.values():
        if school.is_open:
            # Determine color
            if school.name == selected_school:
                color = colors['selected']
            elif school.is_new:
                color = colors['new']
            else:
                color = colors.get(school.ownership, '#000000')
            
            # Calculate marker size based on students
            size = max(10, min(50, school.total_students / 15))
            
            # Get class analysis for hover text
            analysis = school.get_class_analysis()
            problem_count = sum(1 for a in analysis if a['status'] == 'Problematisk')
            
            hover_text = f"<b>{school.name}</b><br>"
            hover_text += f"Elever: {school.total_students}<br>"
            if problem_count > 0:
                hover_text += f"⚠️ {problem_count} problematiska klasser<br>"
            
            fig.add_trace(go.Scattermapbox(
                lat=[school.latitude],
                lon=[school.longitude],
                mode='markers+text',
                marker=dict(
                    size=size,
                    color=color,
                    opacity=0.8
                ),
                text=f"{school.name}<br>{school.total_students} elever",
                textposition="top center",
                textfont=dict(size=9, color='black'),
                hovertemplate=hover_text + '<extra></extra>',
                showlegend=False
            ))
    
    # Add closed schools
    for school in scenario.schools.values():
        if not school.is_open and not school.is_new:
            fig.add_trace(go.Scattermapbox(
                lat=[school.latitude],
                lon=[school.longitude],
                mode='markers+text',
                marker=dict(
                    size=15,
                    color=colors['closed'],
                    symbol='x',
                    opacity=0.7
                ),
                text=f"STÄNGD: {school.name}",
                textposition="top center",
                textfont=dict(size=9, color='red'),
                hovertemplate=f'<b>STÄNGD</b><br>{school.name}<br><extra></extra>',
                showlegend=False
            ))
    
    fig.update_layout(
        mapbox=dict(
            style="carto-positron",
            center=dict(lat=56.9057, lon=12.4914),
            zoom=10
        ),
        height=500,
        margin=dict(l=0, r=0, t=0, b=0)
    )
    
    return fig

# Initialize session state
if 'scenario' not in st.session_state:
    st.session_state.scenario = None
if 'selected_year_scenario' not in st.session_state:
    st.session_state.selected_year_scenario = None

st.title("🔮 Scenarioplanering")
st.markdown("Testa olika scenarier genom att stänga, öppna och flytta elever mellan skolor")

# Load data
data_df = load_data()

# Sidebar controls
with st.sidebar:
    st.header("📋 Scenariokontroller")
    
    # Year selection and initialization
    available_years = sorted(data_df['school_year'].unique())
    selected_year = st.selectbox(
        "Välj läsår",
        options=available_years,
        index=0
    )
    
    if st.button("🆕 Skapa nytt scenario", type="primary", use_container_width=True):
        st.session_state.scenario = ScenarioState(data_df, selected_year)
        st.session_state.selected_year_scenario = selected_year
        st.rerun()
    
    if st.session_state.scenario:
        st.divider()
        
        # Summary metrics
        summary = st.session_state.scenario.get_analysis_summary()
        st.metric("Öppna skolor", summary['total_schools'])
        st.metric("Totalt elever", f"{summary['total_students']:,}")
        
        if summary['problematic_classes'] > 0:
            st.warning(f"⚠️ {summary['problematic_classes']} problematiska klasser")
        
        st.divider()
        
        # School closure
        st.subheader("🚫 Stäng skola")
        
        closeable_schools = [
            s.name for s in st.session_state.scenario.schools.values()
            if s.is_open and s.ownership == 'kommunal' and not s.is_new
        ]
        
        if closeable_schools:
            school_to_close = st.selectbox(
                "Välj skola att stänga",
                options=["Välj..."] + sorted(closeable_schools),
                key="close_school"
            )
            
            if school_to_close != "Välj...":
                # Show info about the school
                school = st.session_state.scenario.schools[school_to_close]
                st.info(f"📊 {school.total_students} elever att omfördela")
                
                # Select target schools
                other_schools = [
                    s.name for s in st.session_state.scenario.schools.values()
                    if s.is_open and s.name != school_to_close
                ]
                
                target_schools = st.multiselect(
                    "Välj mottagande skolor",
                    options=other_schools,
                    key="target_schools"
                )
                
                if st.button("Stäng och omfördela", disabled=len(target_schools) == 0):
                    if st.session_state.scenario.close_school(school_to_close, target_schools):
                        st.success(f"Stängde {school_to_close}")
                        st.rerun()
        else:
            st.info("Inga kommunala skolor kan stängas")
        
        st.divider()
        
        # Open new school
        st.subheader("🏫 Öppna ny skola")
        
        new_school_name = st.text_input("Namn på ny skola", key="new_name")
        
        col1, col2 = st.columns(2)
        with col1:
            new_lat = st.number_input("Latitud", value=56.9057, format="%.4f", key="new_lat")
        with col2:
            new_lon = st.number_input("Longitud", value=12.4914, format="%.4f", key="new_lon")
        
        if st.button("Öppna ny skola", disabled=not new_school_name):
            if st.session_state.scenario.open_new_school(new_school_name, new_lat, new_lon):
                st.success(f"Öppnade {new_school_name}")
                st.rerun()
        
        st.divider()
        
        # Reset scenario
        if st.button("↺ Återställ scenario"):
            st.session_state.scenario = ScenarioState(data_df, st.session_state.selected_year_scenario)
            st.rerun()

# Main content
if st.session_state.scenario:
    # Tabs for different views
    tab1, tab2, tab3 = st.tabs(["📍 Karta", "📊 Klassanalys", "📝 Åtgärdshistorik"])
    
    with tab1:
        st.subheader("Skolkarta med scenarioändringar")
        
        # Map legend
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.markdown("🔵 Kommunal")
        with col2:
            st.markdown("🟢 Privat")
        with col3:
            st.markdown("🟣 Ny skola")
        with col4:
            st.markdown("❌ Stängd")
        
        # Display map
        fig = create_scenario_map(st.session_state.scenario)
        st.plotly_chart(fig, use_container_width=True)
    
    with tab2:
        st.subheader("Klasstorleksanalys")
        
        # Analysis options
        analysis_view = st.radio(
            "Visa",
            ["Översikt", "Detaljerad per skola"],
            horizontal=True
        )
        
        if analysis_view == "Översikt":
            # Summary table
            school_data = []
            for school in st.session_state.scenario.schools.values():
                if school.is_open:
                    analysis = school.get_class_analysis()
                    if analysis:
                        optimal = sum(1 for a in analysis if a['status'] == 'Optimal')
                        acceptable = sum(1 for a in analysis if a['status'] == 'Acceptabel')
                        problematic = sum(1 for a in analysis if a['status'] == 'Problematisk')
                        
                        avg_class_size = np.mean([a['class_size'] for a in analysis])
                        total_classes = sum(a['parallels'] for a in analysis)
                        
                        school_data.append({
                            'Skola': school.name,
                            'Status': '🆕' if school.is_new else '✅',
                            'Elever': school.total_students,
                            'Klasser': total_classes,
                            'Snitt klass': round(avg_class_size, 1),
                            'Optimal': optimal,
                            'Acceptabel': acceptable,
                            'Problem': problematic
                        })
            
            if school_data:
                df = pd.DataFrame(school_data)
                df = df.sort_values('Problem', ascending=False)
                
                # Highlight problematic schools
                def highlight_problems(row):
                    if row['Problem'] > 0:
                        return ['background-color: #ffcccc'] * len(row)
                    elif row['Optimal'] == row['Optimal'] + row['Acceptabel'] + row['Problem']:
                        return ['background-color: #ccffcc'] * len(row)
                    else:
                        return [''] * len(row)
                
                styled_df = df.style.apply(highlight_problems, axis=1)
                st.dataframe(styled_df, use_container_width=True, hide_index=True)
                
                # Summary box
                total_problems = df['Problem'].sum()
                if total_problems > 0:
                    st.error(f"⚠️ Totalt {total_problems} årskurser med problematiska klasstorlekar")
                else:
                    st.success("✅ Alla klasser har acceptabla storlekar")
        
        else:  # Detailed per school
            school_names = [s.name for s in st.session_state.scenario.schools.values() if s.is_open]
            selected_school = st.selectbox("Välj skola", school_names)
            
            if selected_school:
                school = st.session_state.scenario.schools[selected_school]
                analysis = school.get_class_analysis()
                
                if analysis:
                    col1, col2 = st.columns([2, 1])
                    
                    with col1:
                        # Detailed table
                        analysis_df = pd.DataFrame(analysis)
                        analysis_df.columns = ['Årskurs', 'Elever', 'Paralleller', 'Klasstorlek', 'Status']
                        
                        # Color code status
                        def color_status(val):
                            if val == 'Optimal':
                                return 'background-color: #90EE90'
                            elif val == 'Acceptabel':
                                return 'background-color: #FFFFE0'
                            else:
                                return 'background-color: #FFB6C1'
                        
                        styled_df = analysis_df.style.applymap(color_status, subset=['Status'])
                        st.dataframe(styled_df, use_container_width=True, hide_index=True)
                    
                    with col2:
                        st.metric("Totalt elever", school.total_students)
                        st.metric("Totalt klasser", sum(a['parallels'] for a in analysis))
                        
                        avg_size = np.mean([a['class_size'] for a in analysis])
                        st.metric("Snitt klasstorlek", f"{avg_size:.1f}")
                        
                        problems = [a for a in analysis if a['status'] == 'Problematisk']
                        if problems:
                            st.error(f"⚠️ {len(problems)} problematiska årskurser")
    
    with tab3:
        st.subheader("Åtgärdshistorik")
        
        if st.session_state.scenario.actions:
            for i, action in enumerate(reversed(st.session_state.scenario.actions), 1):
                if action['type'] == 'close':
                    st.write(f"**{i}.** Stängde **{action['school']}** ({action['students_moved']} elever)")
                    if action['redistributions']:
                        for school, count in action['redistributions']:
                            st.write(f"   → {count} elever till {school}")
                elif action['type'] == 'open':
                    st.write(f"**{i}.** Öppnade **{action['school']}**")
                elif action['type'] == 'transfer':
                    st.write(f"**{i}.** Flyttade {action['count']} elever i {action['grade']} från {action['from']} till {action['to']}")
        else:
            st.info("Inga åtgärder genomförda än")

else:
    # No scenario created yet
    st.info("👈 Klicka på **'Skapa nytt scenario'** i sidomenyn för att börja planera")
    
    # Show some helpful information
    st.markdown("""
    ### Vad är scenarioplanering?
    
    Med scenarioplanering kan du:
    - **Stänga skolor** och se hur eleverna omfördelas
    - **Öppna nya skolor** på valda platser
    - **Analysera påverkan** på klasstorlekar
    - **Visualisera ändringar** på kartan
    
    Alla ändringar är temporära och påverkar inte den faktiska datan.
    """)