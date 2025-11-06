import streamlit as st

st.set_page_config(
    page_title="Skoldata Falkenberg",
    page_icon="🏫",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("🏫 Skoldata Falkenberg")
st.markdown("### Välj en sida i sidomenyn för att börja")

st.info("""
**Navigera med sidomenyn till vänster →**

- **🗺️ Karta** - Se alla skolor på kartan med elevantal per år
- **📊 Analys** - Analysera klasstorlekar och parallellklasser per skola
- **🔮 Scenario** - Planera scenarier genom att stänga/öppna skolor
""")