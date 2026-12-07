import streamlit as st
import pandas as pd
from google import genai

st.set_page_config(page_title="Dashboard SODECSA", page_icon="🏭", layout="centered")

@st.cache_data(ttl=300)
def load_data():
    sheet_id = "1snmqUnrT-gWoXUHgmSitOrxX1SjsGEaGdGRlhBiRN-4"
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv"
    df = pd.read_csv(url)
        df_fac = pd.read_csv(url_factures)
    df_fac.columns = df_fac.columns.str.strip()  # <-- زيد غير هاد السطر هنا

    return df.dropna(subset=['Date'])

def clean_num(val, default=0.0):
    if pd.isna(val) or str(val).strip() == "":
        return default
    return float(str(val).replace(',', '.'))

col_title, col_btn = st.columns([3, 1])
with col_title:
    st.title("🏭 لوحة مراقبة SODECSA")
with col_btn:
    st.write("")
    if st.button("🔄 تحديث"):
        st.cache_data.clear()
        st.rerun()

df = load_data()

with st.expander("⚙️ ضبط التسعيرة (الكهرباء والخشب)"):
    c_p1, c_p2, c_p3 = st.columns(3)
    prix_jour = c_p1.number_input("سعر النهار (MAD)", value=1.05, step=0.05)
    prix_nuit = c_p2.number_input("سعر الليل (MAD)", value=0.75, step=0.05)
    prix_pointe = c_p3.number_input("سعر الذروة (MAD)", value=1.45, step=0.05)
    prix_bois = st.number_input("سعر طن الخشب (MAD / Tonne)", value=1200.0, step=50.0)

df['Date_DT'] = pd.to_datetime(df['Date'], dayfirst=True, errors='coerce')
df['Temp_C'] = df['Kaeser_Temp'].apply(clean_num)
df['Press_B'] = df['Kaeser_Press'].apply(clean_num)
df['CosPhi_V'] = df['Cos_Phi'].apply(clean_num)
df['Conso_Jour'] = df['Elec_Jour'].apply(clean_num).diff().fillna(0)
df['Conso_Nuit'] = df['Elec_Nuit'].apply(clean_num).diff().fillna(0)
df['Conso_Pointe'] = df['Elec_Pointe'].apply(clean_num).diff().fillna(0)
df['Total_24h'] = df['Conso_Jour'] + df['Conso_Nuit'] + df['Conso_Pointe']
df['Cout_MAD'] = (df['Conso_Jour'] * prix_jour) + (df['Conso_Nuit'] * prix_nuit) + (df['Conso_Pointe'] * prix_pointe)

today = df.iloc[-1]
date_str = str(today['Date'])
temp_val = today['Temp_C']
press_val = today['Press_B']
cosphi_val = today['CosPhi_V']
run_val = clean_num(today['Kaeser_Run'], 1.0)
load_val = clean_num(today['Kaeser_Load'])
eff_val = round((load_val / run_val) * 100.0, 1) if run_val > 0 else 0.0
m_off = int(clean_num(today['Machines_OFF'], 0))
total_24h = int(today['Total_24h'])
cout_24h = round(today['Cout_MAD'], 1)
pointe_share = round((today['Conso_Pointe'] / total_24h) * 100, 1) if total_24h > 0 else 0

if temp_val >= 85.0:
    st.error(f"🚨 تنبيه حرارة مرتفعة في الضاغط: {temp_val} °C!")
elif cosphi_val < 0.90:
    st.warning(f"⚠️ تنبيه معامل القدرة منخفض ({cosphi_val})!")
else:
    st.success(f"✅ الحالة العامة مستقرة ليوم {date_str}")

st.subheader(f"📊 مؤشرات الضاغط والكهرباء ({date_str})")
c1, c2 = st.columns(2)
c1.metric("🌡️ حرارة الضاغط", f"{temp_val} °C")
c2.metric("⚙️ الضغط", f"{press_val} bar")

c3, c4 = st.columns(2)
c3.metric("🔋 كفاءة الضاغط", f"{eff_val} %")
c4.metric("🔌 معامل القدرة", f"{cosphi_val}")

c5, c6 = st.columns(2)
c5.metric("⚡ استهلاك 24h", f"{total_24h} kWh", f"الذروة: {pointe_share}%")
c6.metric("💰 تكلفة الكهرباء", f"{cout_24h} MAD", f"آلات متوقفة: {m_off}")

st.subheader("🪵 تتبع مخزون واستهلاك الخشب (Chaudière)")
if 'Bois_Ajoute' in df.columns:
    df['Bois_In'] = df['Bois_Ajoute'].apply(clean_num)
    df['Bois_Left'] = df['Bois_Reste'].apply(clean_num) if 'Bois_Reste' in df.columns else 0.0
    livraisons = df[df['Bois_In'] > 0].copy()
    
    if len(livraisons) >= 2:
        last_deliv = livraisons.iloc[-1]
        prev_deliv = livraisons.iloc[-2]
        jours_ecoules = max((last_deliv['Date_DT'] - prev_deliv['Date_DT']).days, 1)
        stock_precedent = prev_deliv['Bois_In'] + prev_deliv['Bois_Left']
        conso_periode = max(stock_precedent - last_deliv['Bois_Left'], 0.0)
        conso_par_jour = round(conso_periode / jours_ecoules, 2)
        cout_bois_jour = round(conso_par_jour * prix_bois, 1)
        
        b1, b2 = st.columns(2)
        b1.metric("📅 المدة بين الإضافتين", f"{jours_ecoules} أيام", f"من {prev_deliv['Date']} إلى {last_deliv['Date']}")
        b2.metric("🔥 المستهلك في المدة", f"{round(conso_periode, 2)} طن", f"المعدل: {conso_par_jour} طن/يوم")
        st.info(f"💵 التكلفة اليومية للخشب: **{cout_bois_jour} MAD / يوم** | المخزون المتوفر: **{round(last_deliv['Bois_In'] + last_deliv['Bois_Left'], 2)} طن**")
    elif len(livraisons) == 1:
        first_deliv = livraisons.iloc[-1]
        st.info(f"📦 تم تسجيل أول شحنة بتاريخ **{first_deliv['Date']}** بوزن **{first_deliv['Bois_In']} طن**. عند تسجيل الشحنة القادمة سيظهر معدل الاستهلاك تلقائيًا.")
    else:
        st.warning("أدخل وزن الخشب في عمود Bois_Ajoute في الجدول لبدء الحساب التلقائي.")
else:
    st.warning("أضف عمودين في جدول Google Sheets باسم: Bois_Ajoute و Bois_Reste لتفعيل تتبع الخشب.")

st.subheader("📈 توزيع استهلاك الكهرباء اليومي (kWh)")
chart_df = df.iloc[1:].set_index('Date')[['Conso_Jour', 'Conso_Nuit', 'Conso_Pointe']]
chart_df.columns = ['النهار (Jour)', 'الليل (Nuit)', 'الذروة (Pointe)']
st.bar_chart(chart_df)
st.divider()
st.divider()
st.header("🧾 تتبع الفواتير الشهرية والتنبؤ بالفاتورة القادمة")

url_factures = "https://google.com"

try:
    df_fac = pd.read_csv(url_factures)
    
    # تنظيف وتحويل الأرقام
    num_cols = ['Energie_Facturee_kWh', 'Heures_Pointe_kWh', 'Reactif_kVArh', 'Puissance_Appelee_kVA', 'Cos_Phi_Facture', 'Montant_TTC_MAD']
    for c in num_cols:
        if c in df_fac.columns:
            df_fac[c] = pd.to_numeric(df_fac[c].astype(str).str.replace(',', '.').str.strip(), errors='coerce')

    derniere = df_fac.iloc[-1]
    precedente = df_fac.iloc[-2]
    
    col1, col2, col3 = st.columns(3)
    col1.metric(
        f"فاتورة {derniere['Mois']}",
        f"{derniere['Montant_TTC_MAD']:,.0f} MAD",
        f"{derniere['Montant_TTC_MAD'] - precedente['Montant_TTC_MAD']:,.0f} MAD",
        delta_color="inverse"
    )
    col2.metric(
        "القدرة المطلوبة (kVA)",
        f"{derniere['Puissance_Appelee_kVA']:.0f} kVA",
        f"{derniere['Puissance_Appelee_kVA'] - precedente['Puissance_Appelee_kVA']:.0f} kVA",
        delta_color="inverse"
    )
    col3.metric(
        "الطاقة التفاعلية (Reactif)",
        f"{derniere['Reactif_kVArh']:,.0f} kVArh",
        f"{derniere['Reactif_kVArh'] - precedente['Reactif_kVArh']:,.0f}",
        delta_color="inverse"
    )

    st.subheader("📊 مقارنة الفواتير الشهرية (غشت - نونبر 2026)")
    st.bar_chart(df_fac.set_index('Mois')[['Energie_Facturee_kWh', 'Reactif_kVArh']])

    # التنبؤ بالفاتورة القادمة
    moyenne_mois_kwh = df_fac['Energie_Facturee_kWh'].mean()
    estimation_mad = moyenne_mois_kwh * 1.26
    st.info(f"🔮 **التنبؤ بالفاتورة القادمة (30 يوم):** متوسط الاستهلاك الشهري هو **{moyenne_mois_kwh:,.0f} kWh** (التكلفة التقديرية: **{estimation_mad:,.0f} MAD**).")

except Exception as e:
    st.error(f"الخطأ التقني هو: {e}")


st.subheader("🤖 مستشار الصيانة والطاقة (Gemini)")
if st.button("تحليل بيانات اليوم وإعطاء توصيات"):
    with st.spinner("جاري تحليل البيانات الشاملة..."):
        client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
        prompt = (f"Réponds OBLIGATOIREMENT en langue ARABE claire et professionnelle."
            f"En tant qu'ingénieur maintenance et énergie à SODECSA (Maroc), analyse ce rapport du {date_str} et donne 3 recommandations courtes :\n"
            f"- Compresseur Kaeser : Temp {temp_val}°C, Pression {press_val} bar, Efficacité {eff_val}%\n"
            f"- Énergie 24h : {total_24h} kWh (Coût: {cout_24h} MAD, Pointe: {pointe_share}%), Cos Phi {cosphi_val}\n"
            f"- Machines à l'arrêt : {m_off}"
        )
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )
        st.info(response.text)
