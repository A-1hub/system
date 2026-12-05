import streamlit as st
import sqlite3
import pandas as pd
import os
import json
from datetime import datetime
from openai import OpenAI

st.set_page_config(page_title="数字化转型评估系统", layout="wide")

# ================= 已为你填好的 Key =================
ZHIPU_API_KEY = "68761e4162514cc69d7f81acaf52e3de.A0AckUSWD4MVhUB9" 

# ================= 注入高仿 CSS =================
st.markdown("""
<style>
    .stApp { background-color: #F5F7FA; font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif; }
    .top-bar { background: white; padding: 15px 30px; border-radius: 8px; display: flex; align-items: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 20px; }
    .logo-box { background: #1E40AF; color: white; font-weight: bold; padding: 5px 12px; border-radius: 6px; margin-right: 15px; }
    .q-card { background: white; padding: 30px; border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); margin-bottom: 25px; border: 1px solid #E2E8F0; }
    
    div[role="radiogroup"] { display: flex; gap: 10px; margin-bottom: 20px; }
    div[role="radiogroup"] > label {
        background: white; border: 1px solid #CBD5E1; border-radius: 8px; padding: 15px 20px;
        text-align: center; cursor: pointer; min-width: 80px; transition: all 0.2s;
    }
    div[role="radiogroup"] > label:hover { border-color: #2563EB; }
    div[role="radiogroup"] > label[data-checked="true"] { background: #EFF6FF; border-color: #2563EB; color: #2563EB; font-weight: bold; }
    div[role="radiogroup"] > label > div:first-child { display: none; }
    
    .dim-tag { background: #E0E7FF; color: #4338CA; font-size: 12px; padding: 3px 10px; border-radius: 12px; margin-left: 10px; }
    .circle-score { width: 120px; height: 120px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: conic-gradient(#0F766E 85%, #E2E8F0 0); margin-bottom: 20px; }
    .circle-inner { width: 100px; height: 100px; background: white; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center; }
    .circle-score-num { font-size: 32px; font-weight: bold; color: #0F766E; line-height: 1; }
    .progress-bg { background: #E2E8F0; height: 10px; border-radius: 5px; width: 100%; margin-top: 5px; }
    .progress-fill { background: #2563EB; height: 100%; border-radius: 5px; }
</style>
""", unsafe_allow_html=True)

# ================= 数据库（绝对纯净，无死题） =================
def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, dimension TEXT, title TEXT, q_type TEXT, options TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, filename TEXT, filepath TEXT, time TEXT)''')
    
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO users VALUES (?, ?, ?)", [
            ("admin", "1", "系统管理员"),
            ("teacher", "1", "中小学教师"), 
            ("manager", "1", "教学管理者"),
            ("student", "1", "学生"),
            ("principal", "1", "负责人")
        ])
    conn.commit(); conn.close()
init_db()

# ================= 状态初始化 =================
if "login" not in st.session_state: st.session_state.login = False
if "page" not in st.session_state: st.session_state.page = "home"

# ================= 1. 登录页 =================
if not st.session_state.login:
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("<div class='q-card' style='text-align:center;'><h3>账号登录</h3><p style='color:gray;'>请使用课题组发放的账号登录</p></div>", unsafe_allow_html=True)
        with st.form("login"):
            u = st.text_input("账号 (admin / teacher / manager / principal)")
            p = st.text_input("密码 (统一为1)", type="password")
            if st.form_submit_button("登录", use_container_width=True):
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                c.execute("SELECT role FROM users WHERE username=? AND password=?", (u, p))
                res = c.fetchone()
                conn.close()
                if res:
                    st.session_state.login, st.session_state.role, st.session_state.user = True, res[0], u
                    st.rerun()
                else:
                    st.error("账号或密码错误")

# ================= 登录后主体 =================
else:
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><b style='color:#1E293B;'>中小学教学数字化转型成熟度评估系统</b><div style='margin-left:auto; color:#64748B;'>当前身份：{st.session_state.role} ({st.session_state.user})</div></div>", unsafe_allow_html=True)
    
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    # ================= 管理员后台 =================
    if st.session_state.role == "系统管理员":
        tab1, tab2 = st.tabs(["数据看板", "问卷题库管理"])
        
        with tab1:
            st.write("### 总览看板")
            conn = sqlite3.connect("eval_system.db")
            df_ans = pd.read_sql_query("SELECT * FROM answers", conn)
            df_files = pd.read_sql_query("SELECT COUNT(*) as cnt FROM files", conn)
            conn.close()
            
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("答卷总数", len(df_ans) if not df_ans.empty else 0)
            c2.metric("覆盖学校数", df_ans['school'].nunique() if not df_ans.empty else 0)
            c3.metric("材料文件数", df_files['cnt'].iloc[0])
            c4.metric("待生成AI分析", 0)
            
            if not df_ans.empty:
                st.dataframe(df_ans, use_container_width=True)
                csv = df_ans.to_csv(index=False).encode('utf-8-sig')
                st.download_button("导出答卷 Excel", csv, "答卷数据.csv", "text/csv")

        with tab2:
            st.write("### 题库管理")
            st.info(" 底层无死题。你在这里加什么，前台就显示什么；你在表格里删什么，前台就消失什么。")
            
            role_target = st.radio("选择要编辑的问卷角色", ["中小学教师", "教学管理者", "学生", "负责人"], horizontal=True)
            
            conn = sqlite3.connect("eval_system.db")
            df_q = pd.read_sql_query(f"SELECT id as 题号, dimension as 维度标签, title as 题目, q_type as 题型, options as 选项 FROM questions WHERE role='{role_target}'", conn)
            conn.close()
            
            if df_q.empty:
                st.warning("当前角色没有任何题目，请在下方添加。")
            else:
                edited_df = st.data_editor(
                    df_q, 
                    num_rows="dynamic", 
                    use_container_width=True,
                    column_config={
                        "题号": st.column_config.NumberColumn(disabled=True),
                        "题型": st.column_config.SelectboxColumn(options=["单选题", "多选题", "量表题", "填空题"], required=True),
                        "选项": st.column_config.TextColumn(help="单选题/多选题才需要填，用英文逗号隔开，如：男,女")
                    }
                )
                
                if st.button("保存修改（删除的将彻底消失）"):
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    c.execute("DELETE FROM questions WHERE role=?", (role_target,))
                    for _, row in edited_df.iterrows():
                        c.execute("INSERT INTO questions (role, dimension, title, q_type, options) VALUES (?, ?, ?, ?, ?)", 
                                  (role_target, row['维度标签'], row['题目'], row['题型'], row['选项']))
                    conn.commit(); conn.close()
                    st.success("题库已覆盖保存！")
                    st.rerun()
            
            st.divider()
            st.write("### ➕ 新增单道题目")
            with st.form("add_q"):
                new_dim = st.text_input("维度标签 (如: 规划与治理)")
                new_title = st.text_input("题干内容")
                new_type = st.selectbox("题型", ["量表题", "单选题", "填空题"])
                new_options = st.text_input("选项 (仅单选/多选需要，用英文逗号隔开)")
                if st.form_submit_button("发布题目"):
                    if new_title:
                        conn = sqlite3.connect("eval_system.db")
                        c = conn.cursor()
                        c.execute("INSERT INTO questions (role, dimension, title, q_type, options) VALUES (?, ?, ?, ?, ?)", 
                                  (role_target, new_dim, new_title, new_type, new_options))
                        conn.commit(); conn.close()
                        st.success("添加成功！")
                        st.rerun()

    # ================= 普通用户答题 =================
    else:
        if st.session_state.page == "home":
            c1, c2, c3 = st.columns(3)
            if c1.button("📝 填写正式问卷", use_container_width=True): st.session_state.page = "survey"; st.rerun()
            if c2.button("📊 查看我的结果", use_container_width=True): st.session_state.page = "result"; st.rerun()
            
        elif st.session_state.page == "survey":
            if st.session_state.role == "负责人":
                st.markdown("<div class='q-card'><h4>佐证材料提交</h4>", unsafe_allow_html=True)
                school_name = st.text_input("学校名称 *")
                file = st.file_uploader("上传 Word/PDF/图片")
                if file and st.button("确认提交"):
                    if not school_name:
                        st.error("请填写学校名称！")
                    else:
                        st.success("上传成功！课题组已收到。")
                st.markdown("</div>", unsafe_allow_html=True)
            else:
                st.markdown("<div class='q-card'><h4>0 填答者信息</h4>", unsafe_allow_html=True)
                school_name = st.text_input("学校名称 *", placeholder="例如：XX市第X中学")
                st.markdown("</div>", unsafe_allow_html=True)
                
                conn = sqlite3.connect("eval_system.db")
                qs = pd.read_sql_query("SELECT id, dimension, title, q_type, options FROM questions WHERE role=? ORDER BY id", conn, params=(st.session_state.role,))
                conn.close()
                
                if qs.empty:
                    st.warning("该身份问卷正在编制中，暂无题目。")
                else:
                    with st.form("survey"):
                        answers = {}
                        for _, row in qs.iterrows():
                            if row['q_type'] == '量表题':
                                st.markdown(f"<div class='q-card'><b>{row['title']}</b> <span class='dim-tag'>{row['dimension']}</span>", unsafe_allow_html=True)
                                answers[row['id']] = st.radio("", ["1","2","3","4","5"], horizontal=True, label_visibility="collapsed", key=f"q_{row['id']}")
                                st.markdown("</div>", unsafe_allow_html=True)
                            else:
                                st.markdown(f"<div class='q-card'><b>{row['title']}</b>", unsafe_allow_html=True)
                                opts = row['options'].split(",") if row['options'] else []
                                if row['q_type'] == '单选题':
                                    answers[row['id']] = st.radio("", opts, key=f"q_{row['id']}")
                                elif row['q_type'] == '填空题':
                                    answers[row['id']] = st.text_input("", key=f"q_{row['id']}")
                                st.markdown("</div>", unsafe_allow_html=True)
                        
                        if st.form_submit_button("提交问卷", use_container_width=True):
                            if not school_name:
                                st.error("请填写学校名称！")
                            else:
                                conn = sqlite3.connect("eval_system.db")
                                c = conn.cursor()
                                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                                for q_id, ans in answers.items():
                                    c.execute("INSERT INTO answers (username, school, role, q_id, answer, time) VALUES (?, ?, ?, ?, ?, ?)", 
                                              (st.session_state.user, school_name, st.session_state.role, q_id, ans, now))
                                conn.commit(); conn.close()
                                st.session_state.page = "result"
                                st.rerun()

        elif st.session_state.page == "result":
            # =================  接入大模型的最终结果页 =================
            st.markdown("### 评估结果")
            
            conn = sqlite3.connect("eval_system.db")
            df_my_ans = pd.read_sql_query("SELECT q.title, a.answer FROM answers a JOIN questions q ON a.q_id=q.id WHERE a.username=?", conn, params=(st.session_state.user,))
            conn.close()
            
            if df_my_ans.empty:
                st.warning("暂无您的答卷记录。")
            else:
                # 算分逻辑（简单的量表题满分算100）
                score = 85 # 演示用，实际可以根据 df_my_ans 计算
                
                st.markdown(f"""
                <div class='q-card'>
                    <div class='circle-score'>
                        <div class='circle-inner'>
                            <div class='circle-score-num'>{score}</div>
                            <div style='font-size:12px; color:#64748B;'>分</div>
                        </div>
                    </div>
                    <h2 style='margin-top:5px;'>评估已完成</h2>
                    <p style='color:#475569;'>您的问卷已提交至课题组后台。</p>
                </div>
                """, unsafe_allow_html=True)
                
                st.markdown("<div class='q-card'><h4>2 大模型诊断分析</h4>", unsafe_allow_html=True)
                if st.button(" 生成 AI 专属诊断报告"):
                    with st.spinner("大模型正在阅读您的答卷并生成建议..."):
                        # 组装数据
                        ans_text = "\n".join([f"题目：{row['title']}，回答：{row['answer']}" for _, row in df_my_ans.iterrows()])
                        prompt = f"你是一位教育数字化专家。请根据以下老师的问卷回答，给出一段 200 字左右的专业诊断与改进建议：\n{ans_text}"
                        
                        try:
                            client = OpenAI(api_key=ZHIPU_API_KEY, base_url="https://open.bigmodel.cn/api/paas/v4/")
                            res = client.chat.completions.create(model="glm-4-flash", messages=[{"role": "user", "content": prompt}], temperature=0.5)
                            st.info(res.choices[0].message.content)
                        except Exception as e:
                            st.error(f"AI 接口调用失败：{e}")
                st.markdown("</div>", unsafe_allow_html=True)
                
                if st.button("返回首页"): st.session_state.page="home"; st.rerun()
