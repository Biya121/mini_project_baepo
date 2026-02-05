import os
import base64
import pandas as pd
import requests
import streamlit as st
from openai import OpenAI
import plotly.express as px
from fpdf import FPDF
import urllib.request
import matplotlib.pyplot as plt
import numpy as np
from io import BytesIO
import matplotlib.font_manager as fm

# 1. 초기 설정 및 환경변수
# Streamlit Cloud 배포용: secrets에서 API 키 가져오기
OPENAI_API_KEY = st.secrets.get("OPENAI_API_KEY", "").strip() if hasattr(st, 'secrets') else os.getenv("OPENAI_API_KEY", "").strip()
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

# 페이지 설정
st.set_page_config(
    page_title="SY Global Connect - 수출역량진단 테스트", 
    page_icon="🌐", 
    layout="wide",
    initial_sidebar_state="collapsed"
)

# CSS 스타일
st.markdown("""
<style>
    header {visibility: hidden;}
    [data-testid="stSidebar"] {display: none;}
    
    .block-container {
        padding-top: 2rem !important;
        padding-bottom: 5rem !important;
        max-width: 1200px;
    }
    :root {
        --accent: #051161;
        --accent-weak: rgba(5,17,97,0.10);
    }
    @keyframes fadeInUp {
        from { opacity: 0; transform: translateY(20px); }
        to { opacity: 1; transform: translateY(0); }
    }
    .q-container {
        animation: fadeInUp 0.6s ease-out;
        background: #ffffff;
        padding: 25px;
        border-radius: 16px;
        border: 1px solid #e5e7eb;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
        margin-bottom: 20px;
    }
    .category-tag {
        display: inline-block;
        background: var(--accent-weak);
        color: var(--accent);
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 700;
        margin-bottom: 12px;
    }
    .result-card {
        background: #f8fafc;
        border-radius: 20px;
        padding: 30px;
        border: 1px solid #e2e8f0;
        margin-top: 20px;
        animation: fadeInUp 0.8s ease-in-out;
    }
    .strategy-box {
        background: #ffffff;
        border-left: 5px solid var(--accent);
        padding: 20px;
        border-radius: 8px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.05);
        height: 100%;
        transition: transform 0.2s;
    }
    .strategy-box:hover {
        transform: translateY(-5px);
    }
    .stButton>button {
        background-color: #051161;
        color: white;
        border-radius: 8px;
        font-weight: 600;
        border: none;
        padding: 0.6rem 1.2rem;
    }
    .stButton>button:hover {
        background-color: #030a3d;
        color: white;
    }
</style>
""", unsafe_allow_html=True)

# 세션 상태 초기화
if "step" not in st.session_state: st.session_state.step = 0
if "answers" not in st.session_state: st.session_state.answers = {}
if "show_analysis" not in st.session_state: st.session_state.show_analysis = False
if "ai_report" not in st.session_state: st.session_state.ai_report = ""

# ==========================================
# [기능] 한글 폰트 및 그래프 설정
# ==========================================
def ensure_korean_font():
    if not os.path.exists("assets"):
        os.makedirs("assets")
    font_path = "assets/NanumGothic.ttf"
    if not os.path.exists(font_path):
        url = "https://github.com/google/fonts/raw/main/ofl/nanumgothic/NanumGothic-Regular.ttf"
        try:
            urllib.request.urlretrieve(url, font_path)
        except Exception as e:
            st.error(f"폰트 다운로드 실패: {e}")
    return font_path

def create_radar_chart_image(avg_scores):
    font_path = ensure_korean_font()
    font_prop = fm.FontProperties(fname=font_path, size=12)
    
    categories = list(avg_scores.keys())
    values = list(avg_scores.values())
    
    if not categories:
        return BytesIO()

    N = len(categories)
    angles = [n / float(N) * 2 * np.pi for n in range(N)]
    values += values[:1]
    angles += angles[:1]
    
    fig, ax = plt.subplots(figsize=(6, 6), subplot_kw=dict(polar=True))
    
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    
    plt.xticks(angles[:-1], categories, fontproperties=font_prop, color='#051161')
    ax.tick_params(axis='x', pad=15)
    
    ax.set_rlabel_position(0)
    plt.yticks([1, 2, 3, 4, 5], ["1", "2", "3", "4", "5"], color="grey", size=8)
    plt.ylim(0, 5)
    
    ax.plot(angles, values, linewidth=2, linestyle='solid', color='#051161')
    ax.fill(angles, values, '#051161', alpha=0.1)
    
    buf = BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight', transparent=True, dpi=100)
    buf.seek(0)
    plt.close(fig)
    return buf

# ==========================================
# [클래스] 디자인 PDF 생성기
# ==========================================
class DesignedPDF(FPDF):
    def header(self):
        font_path = ensure_korean_font()
        if os.path.exists(font_path):
            self.add_font("Nanum", "", font_path, uni=True)
            self.add_font("NanumB", "B", font_path, uni=True)
        
        self.set_fill_color(5, 17, 97) # #051161
        self.rect(0, 0, 210, 40, 'F')
        
        self.set_font("NanumB", "B", 24)
        self.set_text_color(255, 255, 255)
        self.cell(0, 25, "GCL 해외 수출 역량 진단 보고서", ln=True, align="C")
        
        self.set_font("Nanum", "", 12)
        self.cell(0, 0, "Global Competitiveness Level Assessment Report", ln=True, align="C")
        self.ln(20)

    def footer(self):
        self.set_y(-25)
        self.set_draw_color(200, 200, 200)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(3)

        self.set_font("Nanum", "", 8)
        self.set_text_color(100, 100, 100)
        
        self.cell(0, 5, "Global E-commerce SEO & Marketing Solution", ln=True, align="C")
        self.cell(0, 5, "Developed by Seyeon Global Connect", ln=True, align="C")
        
        self.set_text_color(150, 150, 150)
        self.cell(0, 5, f'Page {self.page_no()}', 0, 0, 'C')

def create_pdf(report_text, avg_scores, grade_label):
    pdf = DesignedPDF()
    pdf.add_page()
    
    font_path = ensure_korean_font()
    pdf.add_font("Nanum", "", font_path, uni=True)
    pdf.add_font("NanumB", "B", font_path, uni=True)

    # 1. 종합 진단 결과
    pdf.set_font("NanumB", "B", 16)
    pdf.set_text_color(5, 17, 97)
    pdf.cell(0, 10, "1. 종합 진단 결과", ln=True)
    pdf.line(10, 55, 200, 55)
    pdf.ln(5)

    chart_buf = create_radar_chart_image(avg_scores)
    with open("temp_chart.png", "wb") as f:
        f.write(chart_buf.getbuffer())
    
    pdf.image("temp_chart.png", x=15, y=60, w=90)
    
    pdf.set_xy(110, 65)
    pdf.set_font("NanumB", "B", 12)
    pdf.set_fill_color(240, 240, 245)
    pdf.cell(80, 10, "  진단 항목별 점수", ln=True, fill=True)
    
    pdf.set_font("Nanum", "", 11)
    pdf.set_text_color(0)
    y_pos = 75
    for cat, score in avg_scores.items():
        pdf.set_xy(110, y_pos)
        pdf.cell(50, 10, f"  {cat}")
        pdf.set_font("NanumB", "B", 11)
        pdf.cell(30, 10, f"{score:.1f} / 5.0", align="R")
        pdf.line(110, y_pos+10, 190, y_pos+10)
        pdf.set_font("Nanum", "", 11)
        y_pos += 10
        
    total_avg = sum(avg_scores.values()) / len(avg_scores) if avg_scores else 0
    
    pdf.set_xy(110, y_pos + 5)
    pdf.set_fill_color(230, 240, 255) 
    pdf.set_font("NanumB", "B", 12)
    pdf.cell(80, 10, f"  종합 점수: {total_avg*20:.1f}점 / 100점", ln=True, fill=True, align="C")
    
    pdf.set_xy(110, y_pos + 15)
    pdf.set_fill_color(255, 248, 225)
    pdf.set_font("NanumB", "B", 12)
    clean_grade = grade_label.replace("🏆", "").replace("🚀", "").replace("🌱", "").replace("🥚", "").strip()
    pdf.cell(80, 10, f"  진단 등급: {clean_grade}", ln=True, fill=True, align="C")

    # 2. AI 분석
    pdf.ln(50)
    if pdf.get_y() < 170:
        pdf.set_y(170)
        
    pdf.set_font("NanumB", "B", 16)
    pdf.set_text_color(5, 17, 97)
    pdf.cell(0, 10, "2. AI 맞춤형 마케팅 전략", ln=True)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(10)

    pdf.set_font("Nanum", "", 11)
    pdf.set_text_color(0)
    pdf.multi_cell(0, 8, txt=report_text)
    
    # PDF를 바이트로 반환
    return pdf.output()

# 2. 질문 리스트 (15개)
questions = [
    {"cat": "전략/리더쉽", "q": "경영진의 해외 수출 확대 의지가 강력합니까?", "opts": ["매우 높음", "높음", "보통", "낮음", "전혀 없음"]},
    {"cat": "전략/리더쉽", "q": "해외 진출을 위한 예산 및 인력 투자가 이루어지고 있습니까?", "opts": ["매우 적극적 투자", "적극적 투자", "보통", "소극적", "투자 없음"]},
    {"cat": "기술 역량", "q": "매출액 대비 R&D 투자 비중은 어느 정도입니까?", "opts": ["10% 이상", "5~10%", "3~5%", "1~3%", "1% 미만"]},
    {"cat": "기술 역량", "q": "해외 수출에 필요한 국제 인증/규격을 확보하고 있습니까?", "opts": ["다수 보유", "일부 보유", "진행 중", "계획 단계", "없음"]},
    {"cat": "기술 역량", "q": "지식재산권(특허 등)을 통해 기술 보호 장벽을 구축했습니까?", "opts": ["해외 특허 보유", "국내 특허 다수", "국내 특허 소수", "출원 중", "없음"]},
    {"cat": "상품경쟁력", "q": "경쟁사 대비 제품의 품질 및 기술적 차별성이 있습니까?", "opts": ["매우 우수", "우수", "동등", "다소 열위", "매우 열위"]},
    {"cat": "상품경쟁력", "q": "타겟 시장에서의 가격 경쟁력은 어느 수준입니까?", "opts": ["매우 높음", "높음", "적정 수준", "다소 낮음", "매우 낮음"]},
    {"cat": "마케팅 역량", "q": "해외 마케팅을 전담하는 전문 인력이 있습니까?", "opts": ["3명 이상", "2명", "1명", "겸직 인력 있음", "없음"]},
    {"cat": "마케팅 역량", "q": "해외 전시회 참가 등 홍보 활동을 정기적으로 수행합니까?", "opts": ["연 3회 이상", "연 1~2회", "격년 참가", "계획 있음", "참가 안 함"]},
    {"cat": "마케팅 역량", "q": "타겟 국가의 시장 동향을 주기적으로 모니터링합니까?", "opts": ["전문 기관 활용", "자체 조사(매월)", "자체 조사(분기)", "비정기적 확인", "안 함"]},
    {"cat": "네트워크", "q": "현재 유지 중인 해외 바이어/고객사는 몇 개사입니까?", "opts": ["10개사 이상", "5~9개사", "3~4개사", "1~2개사", "없음"]},
    {"cat": "네트워크", "q": "현지 유통 채널(온/오프라인)을 확보하고 있습니까?", "opts": ["다양한 채널 보유", "주요 채널 보유", "단일 채널", "확보 시도 중", "없음"]},
    {"cat": "네트워크", "q": "해외 거점(지사, 에이전트 등)을 운영하고 있습니까?", "opts": ["현지 법인", "현지 지사", "연락 사무소", "에이전트 활용", "없음"]},
    {"cat": "ESG 역량", "q": "친환경 인증 취득 등 환경(E) 경영을 실천하고 있습니까?", "opts": ["매우 적극적", "적극적", "보통", "미흡", "전혀 안 함"]},
    {"cat": "ESG 역량", "q": "노동 인권 및 공급망 윤리 등 사회적 책임(S)을 준수합니까?", "opts": ["엄격 준수", "준수", "보통", "일부 미흡", "고려 안 함"]}
]

# [중요] 오류 방지를 위한 세션 자동 초기화 로직
# 기존에 저장된 step이 질문 개수(15개)보다 많으면 초기화
if st.session_state.step > len(questions):
    st.session_state.step = 0
    st.session_state.answers = {}
    st.session_state.show_analysis = False
    st.rerun()

def calculate_scores():
    cat_scores = {}
    for i, ans in st.session_state.answers.items():
        if i < len(questions):
            q = questions[i]
            try:
                score = 5 - q["opts"].index(ans)
                cat_scores[q["cat"]] = cat_scores.get(q["cat"], []) + [score]
            except ValueError:
                continue
    
    if not cat_scores:
        return {}, 0
        
    avg_scores = {k: sum(v)/len(v) for k, v in cat_scores.items()}
    total_avg = sum(avg_scores.values()) / len(avg_scores) if avg_scores else 0
    return avg_scores, total_avg

# ==========================================
# 4. 메인 UI 레이아웃
# ==========================================
col_header_L, col_header_R = st.columns([8, 2])
with col_header_L:
    st.title("세연 글로벌 커넥트")
    st.subheader("🚀 수출역량진단 테스트(GCL Index)")
    st.caption("기업의 현재 수출 역량을 진단하고 AI 기반의 맞춤형 전략을 제안받으세요.")

tab1, tab2 = st.tabs(["📊 역량 진단", "🎯 마케팅 전략"])

with tab1:
    if not st.session_state.show_analysis:
        # 진행바: 값은 1.0을 넘지 않도록 제한
        progress = min(st.session_state.step / len(questions), 1.0)
        st.progress(progress)
        
        for i in range(st.session_state.step + 1):
            if i >= len(questions): break
            item = questions[i]
            st.markdown(f'''
                <div class="q-container">
                    <span class="category-tag">{item["cat"]}</span>
                    <p style="font-size: 1.1rem; font-weight: 600; color: #1e293b;">
                        {i+1}. {item["q"]}
                    </p>
                </div>
            ''', unsafe_allow_html=True)
            
            ans = st.radio(
                f"q_{i}", 
                item["opts"], 
                index=None, 
                key=f"ans_{i}", 
                label_visibility="collapsed",
                horizontal=True
            )
            
            if ans and st.session_state.step == i:
                st.session_state.answers[i] = ans
                st.session_state.step += 1
                st.rerun()

        if st.session_state.step >= len(questions):
            st.success("모든 문항에 답변하셨습니다.")
            if st.button("결과 분석 보기 ✨", type="primary", use_container_width=True):
                st.session_state.show_analysis = True
                st.rerun()
    else:
        avg_scores, total_avg = calculate_scores()
        total_score_100 = total_avg * 20
        
        if total_score_100 >= 80:
            grade_label = "글로벌 강소기업 🏆"
            delta_color_type = "normal"
        elif total_score_100 >= 70:
            grade_label = "수출 유망 기업 🚀"
            delta_color_type = "normal"
        elif total_score_100 >= 60:
            grade_label = "수출 도약 기업 🌱"
            delta_color_type = "off"
        else:
            grade_label = "수출 준비 단계 🥚"
            delta_color_type = "inverse"
        
        st.markdown('<div class="result-card">', unsafe_allow_html=True)
        col_res1, col_res2 = st.columns([4, 6])
        
        with col_res1:
            st.metric(
                "종합 GCL 지수", 
                f"{total_score_100:.1f}점 / 100점", 
                delta=grade_label,
                delta_color=delta_color_type
            )
            
            df = pd.DataFrame(list(avg_scores.items()), columns=["항목", "점수"])
            fig = px.line_polar(df, r="점수", theta="항목", line_close=True, range_r=[0,5])
            fig.update_traces(fill='toself', line_color='#051161')
            fig.update_layout(margin=dict(t=20, b=20, l=20, r=20))
            st.plotly_chart(fig, use_container_width=True)

        with col_res2:
            st.subheader("💡 AI 전략 리포트")
            
            if not st.session_state.ai_report and client:
                with st.spinner("AI가 진단 결과를 분석하여 전략을 수립 중입니다..."):
                    try:
                        prompt = f"""
                        기업의 GCL(Global Competitiveness Level) 수출 역량 진단 결과는 다음과 같습니다:
                        종합 점수: {total_avg:.2f} / 5.0 (100점 환산: {total_score_100:.1f}점)
                        기업 등급: {grade_label}
                        항목별 점수: {avg_scores}
                        
                        이 기업이 '{grade_label}' 단계에서 다음 단계로 성장하기 위한 
                        구체적인 수출 마케팅 전략과 보완점을 3가지 핵심 포인트로 제안해줘.
                        말투는 전문 컨설턴트처럼 정중하게 해줘.
                        """
                        resp = client.chat.completions.create(
                            model="gpt-4o-mini", 
                            messages=[{"role":"user", "content": prompt}]
                        )
                        st.session_state.ai_report = resp.choices[0].message.content
                    except Exception as e:
                        st.error("AI 서비스 연결 실패. 잠시 후 다시 시도해주세요.")
                        st.session_state.ai_report = "분석 내용을 불러올 수 없습니다."
            
            st.write(st.session_state.ai_report)

        st.markdown('</div>', unsafe_allow_html=True)
        
        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            if st.button("🔄 진단 다시하기", use_container_width=True):
                for key in list(st.session_state.keys()): del st.session_state[key]
                st.rerun()
        with col_btn2:
            try:
                if st.session_state.ai_report:
                    # 1. create_pdf 함수는 생성된 PDF의 '바이트 데이터'를 반환합니다.
                    pdf_bytes = create_pdf(
                        st.session_state.ai_report, 
                        avg_scores, 
                        grade_label
                    )
                    
                    # 2. 반환받은 pdf_bytes를 데이터로 직접 넣습니다.
                    st.download_button(
                        label="📄 리포트 PDF 다운로드", 
                        data=pdf_bytes, 
                        file_name="GCL_Report.pdf", 
                        mime="application/pdf", 
                        use_container_width=True
                    )
            except Exception as e:
                # 구체적인 에러 확인을 위해 로그 출력
                st.error(f"PDF 생성 중 오류가 발생했습니다: {e}")

with tab2:
    if not st.session_state.show_analysis:
        st.info("👈 [역량 진단] 탭에서 진단을 먼저 완료해주세요.")
    else:
        st.header("🎯 맞춤형 마케팅 로드맵")
        st.caption("진단 결과를 바탕으로 제안하는 단계별 실행 계획입니다.")
        
        row1_1, row1_2 = st.columns(2)
        with row1_1:
            st.markdown('''
                <div class="strategy-box">
                    <h3>Step 1. 인프라 최적화</h3>
                    <p>수출 서류 자동화 시스템 도입 및 국가별 타겟 SEO 페이지 구축을 통해 디지털 수출 기반을 마련하세요.</p>
                </div>
            ''', unsafe_allow_html=True)
        with row1_2:
            st.markdown('''
                <div class="strategy-box">
                    <h3>Step 2. 시장 검증</h3>
                    <p>소규모 테스트 마케팅을 통해 타겟 국가의 반응을 살피고 제품의 현지화(Localization) 포인트를 발굴하세요.</p>
                </div>
            ''', unsafe_allow_html=True)
            
        st.write("") 
        
        row2_1, row2_2 = st.columns(2)
        with row2_1:
            st.markdown('''
                <div class="strategy-box">
                    <h3>Step 3. 바이어 발굴</h3>
                    <p>AI 바이어 매칭 엔진을 활용하여 유효 잠재 고객사를 리스트업하고 콜드메일 캠페인을 진행하세요.</p>
                </div>
            ''', unsafe_allow_html=True)
        with row2_2:
            st.markdown('''
                <div class="strategy-box">
                    <h3>Step 4. 네트워크 확장</h3>
                    <p>현지 유력 전시회 참가 및 무역 사절단 활동을 통해 오프라인 네트워크를 강화하고 신뢰도를 높이세요.</p>
                </div>
            ''', unsafe_allow_html=True)


# ---------------------------------------------------------
# Footer (화면 하단)
# ---------------------------------------------------------
st.divider()
st.markdown("""
<div style='text-align: center; color: #718096; font-size: 0.9em;'>
    <p>Global Competence Level Test | 수출역량진단 테스트</p>
    <p>Developed by Seyeon Global Connect</p>
</div>
""", unsafe_allow_html=True)