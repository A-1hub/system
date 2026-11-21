import streamlit as st
from openai import OpenAI
import sqlite3
from datetime import datetime
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import json

# ================= 极简专业 UI & 自适应设置 =================
st.set_page_config(page_title="心理测评系统", layout="wide")

# 强行覆盖样式
st.markdown("""
<style>
    .stApp { background-color: #FFFFFF; }
    html, body, [class*="css"] { font-size: 16px !important; }
    
    .login-title {
        font-size: 24px !important;
        font-weight: bold !important;
        text-align: center;
        margin-bottom: 30px;
        margin-top: 10vh;
    }

    .page-title {
        font-size: 22px !important;
        font-weight: bold !important;
        margin-bottom: 25px;
        border-bottom: 1px solid #E0E0E0;
        padding-bottom: 10px;
    }

    .record-card {
        border: 1px solid #E0E0E0;
        border-radius: 8px;
        padding: 24px;
        margin-bottom: 20px;
        background-color: #FFFFFF;
        box-shadow: 0 1px 4px rgba(0,0,0,0.05);
    }
    
    .record-id { font-size: 18px !important; font-weight: bold !important; margin-bottom: 15px; color: #2C3E50; }
    .record-info { font-size: 16px !important; color: #333333; line-height: 1.8; margin-bottom: 10px; }
    
    .advice-box {
        background-color: #F8F9FA;
        padding: 12px 15px;
        border-radius: 4px;
        font-size: 16px !important;
        color: #555555;
        margin-top: 10px;
        margin-bottom: 15px;
        border-left: 3px solid #A0A0A0;
    }

    /* 拦截红点改色 */
    div[data-baseweb="radio"] div[aria-checked="true"] > div,
    div[data-baseweb="radio"] input:checked + div {
        background-color: #4A90E2 !important;
        border-color: #4A90E2 !important;
        color: #4A90E2 !important;
    }
    div[data-baseweb="radio"] input:checked + div > div {
        background-color: #FFFFFF !important; 
    }
    
    .stButton>button {
        background-color: #4A90E2 !important;
        color: white !important;
        border-radius: 4px !important;
        border: none !important;
        padding: 10px 24px !important;
        font-size: 16px !important;
        width: 100%;
    }
    
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# ⚠️ 这里填入你的智谱 Key
ZHIPU_API_KEY = st.secrets["ZHIPU_API_KEY"]
# ================= 数据库 =================
def init_db():
    conn = sqlite3.connect("reports.db")
    c = conn.cursor()
    # 🔥 新增了 dims 字段用于存维度分数
    c.execute('''CREATE TABLE IF NOT EXISTS records
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  name TEXT, role TEXT, score INTEGER, level TEXT,
                  advice TEXT, report TEXT, time TEXT, dims TEXT)''')
    conn.commit()
    conn.close()
init_db()

# ================= 题目与维度数据 =================
OPTIONS = ["从不", "偶尔", "有时", "经常", "总是"]

DIMENSIONS = {
    "学生": ["生理与情绪", "人际关系", "学业与考试", "压力与疲劳"],
    "家长": ["成绩与未来", "同侪与环境", "沟通与教育", "身心与安全"],
    "教师": ["工作与负荷", "家校与管理", "职业与认同", "身心与耗竭"]
}

QUESTIONS = {
    "学生": [
        "1. 你是否经常感到紧张、着急或难以放松？", "2. 你是否容易因为一点小事而感到心烦或发脾气？",
        "3. 你是否经常感到心慌、心跳加速或呼吸急促？", "4. 你是否在夜间醒来或入睡前感到莫名地焦虑？",
        "5. 你是否经常感到头晕、胃部不适或肌肉紧张疼痛？", "6. 你是否在人群中、当众讲话或被注视时感到不安？",
        "7. 你是否经常担心自己给同学或老师留下不好的印象？", "8. 你是否害怕与同学发生争执或被人孤立？",
        "9. 你是否经常因为担心别人的看法而避免某些社交活动？", "10. 你是否觉得很难向他人表达自己的真实想法与感受？",
        "11. 一听说要考试，你的心里是否会立刻感到紧张？", "12. 你是否在考试前或考试中频繁出现手心出汗、脑子空白？",
        "13. 你是否总是担心自己考不好或排名下降？", "14. 考试结束后，你是否会长时间反复纠结自己答错的题目？",
        "15. 面对关键性考试，你是否会因为过度焦虑而影响正常发挥？", "16. 你是否每天一想到要写作业就感到沉重与烦躁？",
        "17. 你是否经常因为作业太多或不会做而感到崩溃或哭泣？", "18. 你是否因为学习任务而经常熬夜，并感到身体疲惫？",
        "19. 你是否因为学业压力而无法集中注意力去做其他事情？", "20. 你是否感到学习压力已经严重影响到了你日常的快乐？"
    ],
    "家长": [
        "1. 你是否经常因为孩子的成绩不理想而感到焦虑？", "2. 你是否担心孩子考不上好学校、未来找不到好工作？",
        "3. 看到别人家孩子在补课或学特长，你是否会感到着急？", "4. 你是否经常因为辅导孩子作业而发生冲突或发脾气？",
        "5. 你是否担心孩子在学习上缺乏自觉性、贪玩分心？", "6. 周围家长都在“鸡娃”，你是否会觉得不跟着做心里没底？",
        "7. 你是否因为孩子所在的班级或学校竞争激烈而倍感压力？", "8. 你是否会因为老师对孩子的评价或点名而感到紧张？",
        "9. 你是否担心自己无法为孩子提供足够的教育资源？", "10. 在家长群或朋友圈看到别人的育儿动态时，你是否会焦虑？",
        "11. 你是否经常怀疑自己的教育方法是否正确？", "12. 当孩子出现情绪或行为问题时，你是否感到束手无策？",
        "13. 你是否担心自己不懂如何科学地引导孩子成长？", "14. 你是否觉得自己和孩子之间的沟通越来越困难？",
        "15. 你是否因为兼顾工作与陪伴孩子而感到精力憔悴？", "16. 你是否总是担心孩子在学校的安全与健康？",
        "17. 你是否容易因为孩子的一点小毛病就过度紧张？", "18. 你是否很难控制自己，总是忍不住反复叮嘱孩子？",
        "19. 一想到孩子的升学压力，你是否会感到心慌或失眠？", "20. 你是否觉得育儿带来的精神压力已经超出了承受范围？"
    ],
    "教师": [
        "1. 你是否经常因为工作负荷过大而感到身心疲惫？", "2. 面对繁重的教学任务和考核指标，你是否感到压力很大？",
        "3. 你是否在下班后依然难以从工作状态中抽离出来？", "4. 处理学生之间的冲突或违纪问题时，你是否感到心烦意乱？",
        "5. 你是否经常担心学生的成绩达不到预期或影响排名？", "6. 当遇到难以沟通的家长时，你是否会感到焦虑或无奈？",
        "7. 你是否觉得学校的管理制度或行政任务让你喘不过气？", "8. 你是否在课堂上因为学生不配合而感到情绪失控？",
        "9. 你是否经常因为工作而牺牲了陪伴家人或个人的休息时间？", "10. 你是否经常在夜里或周末想起工作上的烦心事？",
        "11. 你是否觉得自己的付出得不到相应的认可或回报？", "12. 面对日益复杂的教育环境和学生心理问题，你是否感到力不从心？",
        "13. 你是否经常在公开课、赛课或评比前感到严重失眠？", "14. 你是否很难平衡“抓成绩”与“关注学生心理健康”之间的关系？",
        "15. 听到别人对教师职业的负面评价时，你是否会感到委屈或愤怒？", "16. 你是否经常感到头痛、嗓子痛或肠胃不适等职业病症状？",
        "17. 你在面对职业发展瓶颈时，是否会感到深深的焦虑？", "18. 你是否觉得身边的同事也普遍处于高压状态？",
        "19. 你是否经常觉得自己的情绪比以往更容易急躁、缺乏耐心？", "20. 总体来说，你是否觉得教师这份工作让你感到心理压力超负荷？"
    ]
}

KNOWLEDGE_BASE = {
    "学生": {
        "焦虑水平较低": "【专业知识注入】：SAS常模显示该生处于正常区间。皮亚杰认知发展理论指出，适度的学业压力能促进认知图式的同化与顺应。建议维持现有的正强化机制，保持健康的心理弹性。",
        "轻度焦虑": "【专业知识注入】：该生存在轻度状态焦虑。建议引入 CBT（认知行为疗法）中的认知重构技术，引导学生识别非理性信念，同时采用正念减压（MBSR）缓解躯体化症状。",
        "中度焦虑": "【专业知识注入】：该生焦虑水平已影响日常效能。需结合学校心理辅导系统，建立‘家庭-学校’协同干预机制。可采用系统脱敏法，逐步降低对考试和人际评价的敏感性。",
        "重度焦虑": "【专业知识注入】：该生处于高焦虑应激状态。基于生态学视角，需立即启动危机干预预案，建议转介至专业临床心理咨询机构进行深度评估。"
    },
    "家长": {
        "焦虑水平较低": "【专业知识注入】：家长教育焦虑处于健康阈值。基于布朗芬布伦纳生态系统理论，家庭微观系统环境良好。建议继续保持民主型教养方式。",
        "轻度焦虑": "【专业知识注入】：家长存在轻度教养焦虑。建议引入‘边界感’概念，避免过度卷入孩子的学业。采用积极倾听技术，降低过度条件性积极关注。",
        "中度焦虑": "【专业知识注入】：家长焦虑已引发家庭互动张力。建议开展家庭治疗，调整‘三角化’的关系模式。家长需建立独立的自我价值感。",
        "重度焦虑": "【专业知识注入】：家长处于高焦虑状态。需引导家长进行情绪管理训练，若出现严重失眠或情绪失控，建议寻求专业的家庭心理咨询支持。"
    },
    "教师": {
        "焦虑水平较低": "【专业知识注入】：教师职业倦怠感较低，心理资本充足。建议持续进行积极心理建设，维持良好的职业认同感与教学效能感。",
        "轻度焦虑": "【专业知识注入】：教师出现轻度情绪耗竭。建议采用合理情绪疗法（RET）调整对不合理考核指标的看法，建立工作与生活的边界。",
        "中度焦虑": "【专业知识注入】：教师出现中度职业倦怠。学校组织层面应提供员工援助计划（EAP），个人可采用渐进式肌肉放松训练。",
        "重度焦虑": "【专业知识注入】：教师处于严重心理耗竭状态。需警惕抑郁情绪共病，建议休假或调整教学岗位，并寻求专业的心理督导及医疗干预。"
    }
}

# ================= 状态初始化 =================
if "role" not in st.session_state: st.session_state.role = None
if "page" not in st.session_state: st.session_state.page = "survey"
if "current_result" not in st.session_state: st.session_state.current_result = None

# ================= 页面渲染 =================

if st.session_state.role is None:
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("<div class='login-title'>心理测评系统</div>", unsafe_allow_html=True)
        role = st.selectbox("身份", ["学生", "家长", "教师", "管理员"], label_visibility="collapsed")
        name = st.text_input("称呼", placeholder="请输入称呼", label_visibility="collapsed")
        if st.button("进入系统"):
            if name.strip() == "":
                st.warning("请填写称呼")
            else:
                st.session_state.role = role
                st.session_state.name = name
                st.session_state.page = "admin" if role == "管理员" else "survey"
                st.rerun()

else:
    st.sidebar.write(f"身份：{st.session_state.role}")
    st.sidebar.write(f"用户：{st.session_state.name}")
    if st.sidebar.button("退出系统"):
        st.session_state.role = None
        st.rerun()
    
    col1, col2, col3 = st.columns([1, 3, 1])
    with col2:
        # ================= 答题页 =================
        if st.session_state.page == "survey":
            st.markdown(f"<div class='page-title'>答题页面 - {st.session_state.name}</div>", unsafe_allow_html=True)
            with st.form("survey_form"):
                answers = []
                current_questions = QUESTIONS[st.session_state.role]
                for i, q in enumerate(current_questions):
                    st.markdown(f"**{q}**")
                    ans = st.radio(f"q{i}", OPTIONS, horizontal=True, label_visibility="collapsed", key=f"q_{i}")
                    answers.append(ans)
                    st.write("") 
                submit = st.form_submit_button("提交", disabled=len(answers) < 20)

            if submit:
                scores = [OPTIONS.index(a) + 1 for a in answers]
                total_score = sum(scores)
                
                dim_scores = [
                    sum(scores[0:5]),
                    sum(scores[5:10]),
                    sum(scores[10:15]),
                    sum(scores[15:20])
                ]
                
                if total_score <= 40: level, advice = "焦虑水平较低", "情绪状态稳定。建议保持规律作息。"
                elif total_score <= 60: level, advice = "轻度焦虑", "存在情绪波动。建议尝试放松技巧。"
                elif total_score <= 80: level, advice = "中度焦虑", "已对日常生活产生影响。建议寻求辅导。"
                else: level, advice = "重度焦虑", "严重影响生活。建议预约专业咨询。"

                st.success("问卷提交成功，系统已生成初评。")
                st.info("正在为您生成深度分析报告，请稍候...")
                
                professional_context = KNOWLEDGE_BASE.get(st.session_state.role, {}).get(level, "无特定文献参考。")
                prompt = f"""
                你是一位资深的临床心理学专家。请根据以下提供的【问卷数据】和【专业文献背景】，为用户生成一份学术化、严谨的心理分析报告。
                【问卷数据】
                身份：{st.session_state.role}
                称呼：{st.session_state.name}
                总分：{total_score}（满分100分）。系统定级：{level}。
                【专业文献背景】（必须作为核心理论依据）
                {professional_context}
                要求：
                1. 报告开头称呼用户，指出其状态。
                2. 结合上述【专业文献背景】中的理论，用专业但不晦涩的语言进行深度剖析。
                3. 给出2条基于该理论背景的具体干预建议。
                4. 绝对禁止使用任何模板占位符，字数在 300-400 字左右。
                """

                try:
                    client = OpenAI(api_key=ZHIPU_API_KEY, base_url="https://open.bigmodel.cn/api/paas/v4/")
                    response = client.chat.completions.create(
                        model="glm-4-flash", 
                        messages=[{"role": "user", "content": prompt}], 
                        temperature=0.2,
                        stream=True 
                    )
                    
                    report_placeholder = st.empty()
                    report_text = ""
                    
                    for chunk in response:
                        if chunk.choices[0].delta.content:
                            report_text += chunk.choices[0].delta.content
                            report_placeholder.markdown(f"### 专属分析报告生成中...\n\n{report_text}")
                    
                    conn = sqlite3.connect("reports.db")
                    c = conn.cursor()
                    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    # 把维度分转为 JSON 字符串存入
                    dims_json = json.dumps(dim_scores)
                    c.execute("INSERT INTO records (name, role, score, level, advice, report, time, dims) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", 
                              (st.session_state.name, st.session_state.role, total_score, level, advice, report_text, now, dims_json))
                    conn.commit()
                    conn.close()

                    st.session_state.current_result = {
                        "score": total_score, "level": level, "advice": advice, "report": report_text, 
                        "dims": dim_scores 
                    }
                    st.session_state.page = "result"
                    st.rerun()
                except Exception as e:
                    st.error(f"生成失败: {e}")

        # ================= 结果页 =================
        elif st.session_state.page == "result":
            res = st.session_state.current_result
            
            if res['score'] >= 80:
                st.error("🚨 **紧急提示：** 测评结果显示您近期的心理压力处于极高水平，已达到重度预警线。")
                st.warning("📞 **全国24小时心理援助热线：** 400-161-9995。请记住，您不是一个人，寻求帮助是勇敢的表现，建议立即联系学校辅导员或专业心理咨询师。")
                st.write("---")

            st.markdown("<div class='page-title'>答题结果</div>", unsafe_allow_html=True)
            st.write(f"测评得分：**{res['score']} 分**")
            st.write(f"测评结果：**{res['level']}**")
            st.write(f"基础建议：{res['advice']}")
            
            st.write("---")
            st.markdown("### 多维度心理状态雷达图")
            st.write("图中蓝色区域越往外凸出，代表该维度的压力越显著。最外圈为满分25分。")
            
            categories = DIMENSIONS[st.session_state.role]
            values = res['dims']
            N = len(categories)

            angles = [n / float(N) * 2 * np.pi for n in range(N)]
            angles += angles[:1]
            values_plot = values + values[:1]

            plt.rcParams['font.sans-serif'] = ['SimHei'] 
            plt.rcParams['axes.unicode_minus'] = False
            
            fig, ax = plt.subplots(figsize=(6, 6), subplot_kw=dict(polar=True))
            fig.patch.set_facecolor('#FFFFFF') 
            ax.set_facecolor('#FAFAFA') 

            plt.xticks(angles[:-1], categories, color='#333333', size=12)
            ax.set_rlabel_position(0)
            plt.yticks([5, 10, 15, 20, 25], ["5", "10", "15", "20", "25"], color="grey", size=9)
            plt.ylim(0, 25)

            ax.plot(angles, values_plot, linewidth=2, linestyle='solid', color='#4A90E2')
            ax.fill(angles, values_plot, color='#4A90E2', alpha=0.3)

            st.pyplot(fig)
            plt.close(fig)

            st.write("---")
            st.markdown("### 专属深度分析报告")
            st.write(res['report'])
            
            st.write("---")
            col_btn1, col_btn2 = st.columns(2)
            with col_btn1:
                if st.button("返回首页 / 重新测试"):
                    st.session_state.current_result = None
                    st.session_state.page = "survey"
                    st.rerun()
            with col_btn2:
                if st.button("查看历史记录"):
                    st.session_state.page = "history"
                    st.rerun()

        # ================= 个人历史记录页 =================
        elif st.session_state.page == "history":
            st.markdown("<div class='page-title'>历史答题记录</div>", unsafe_allow_html=True)
            conn = sqlite3.connect("reports.db")
            c = conn.cursor()
            # 查询时把 dims 也查出来
            c.execute("SELECT score, level, report, time, dims FROM records WHERE name=? AND role=? ORDER BY id DESC", 
                      (st.session_state.name, st.session_state.role))
            records = c.fetchall()
            conn.close()

            if not records:
                st.write("暂无记录")
            else:
                chart_data = pd.DataFrame({
                    "测试次数": [f"第{i+1}次" for i in range(len(records))],
                    "分数": [r[0] for r in records[::-1]]
                })
                st.write("📈 **心理压力趋势图**")
                st.line_chart(chart_data.set_index("测试次数"))
                st.divider()

                for i, (score, level, report, time, dims_json) in enumerate(records):
                    st.write(f"### 记录时间：{time}")
                    st.write(f"得分：**{score}** | 评价：**{level}**")
                    
                    # 🔥 在历史记录里重现每次的雷达图
                    if dims_json:
                        try:
                            dims = json.loads(dims_json)
                            categories = DIMENSIONS[st.session_state.role]
                            N = len(categories)
                            angles = [n / float(N) * 2 * np.pi for n in range(N)]
                            angles += angles[:1]
                            values_plot = dims + dims[:1]

                            fig, ax = plt.subplots(figsize=(4, 4), subplot_kw=dict(polar=True))
                            fig.patch.set_facecolor('#FFFFFF') 
                            ax.set_facecolor('#FAFAFA') 
                            plt.xticks(angles[:-1], categories, color='#333333', size=10)
                            ax.set_rlabel_position(0)
                            plt.yticks([5, 10, 15, 20, 25], ["5", "10", "15", "20", "25"], color="grey", size=8)
                            plt.ylim(0, 25)
                            ax.plot(angles, values_plot, linewidth=2, linestyle='solid', color='#4A90E2')
                            ax.fill(angles, values_plot, color='#4A90E2', alpha=0.3)
                            st.pyplot(fig)
                            plt.close(fig)
                        except:
                            pass
                            
                    with st.expander("查看详细专属分析报告"):
                        st.write(report)
                    st.write("---")
                    
            if st.button("返回答题"):
                st.session_state.page = "survey"
                st.rerun()

        # ================= 管理员后台 =================
        elif st.session_state.page == "admin":
            st.markdown("<div class='page-title'>后台数据记录</div>", unsafe_allow_html=True)
            
            conn = sqlite3.connect("reports.db")
            c = conn.cursor()
            c.execute("SELECT id, name, role, score, level, advice, report FROM records ORDER BY id DESC")
            records = c.fetchall()
            conn.close()

            if not records:
                st.write("暂无记录")
            else:
                for r in records:
                    r_id, r_name, r_role, r_score, r_level, r_advice, r_report = r
                    
                    is_danger = r_score >= 80
                    danger_tag = " 🔴 [高危预警]" if is_danger else ""
                    border_color = "#FF4B4B" if is_danger else "#E0E0E0"
                    
                    st.markdown(f"""
                    <div class="record-card" style="border: 2px solid {border_color};">
                        <div class="record-id">记录编号：{r_id} {danger_tag}</div>
                        <div class="record-info"><strong>身份：</strong> {r_name} ({r_role})</div>
                        <div class="record-info"><strong>评价：</strong> {r_level} （得分：{r_score}）</div>
                        <div class="advice-box">
                            <strong>改进建议：</strong><br>{r_advice}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    with st.expander("查看详细专属分析报告"):
                        st.info(r_report)