import streamlit as st
import sqlite3
import pandas as pd
import os
from datetime import datetime
from openai import OpenAI

st.set_page_config(page_title="数字化转型评估系统", layout="wide")

try:
    ZHIPU_API_KEY = st.secrets["ZHIPU_API_KEY"]
except:
    ZHIPU_API_KEY = "68761e4162514cc69d7f81acaf52e3de.A0AckUSWD4MVhUB9" 

st.markdown("""
<style>
    .stApp { background-color: #F5F7FA; font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif; }
    .top-bar { background: white; padding: 12px 24px; border-radius: 8px; display: flex; align-items: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 20px; }
    .logo-box { background: #2563EB; color: white; font-weight: bold; padding: 6px 12px; border-radius: 6px; margin-right: 15px; font-size: 16px; }
    .nav-text { font-size: 16px; font-weight: bold; color: #1E293B; }
    .nav-right { margin-left: auto; color: #64748B; font-size: 14px; }
    .metric-card { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); margin-bottom: 15px; border: 1px solid #F1F5F9; }
    .metric-value { font-size: 28px; font-weight: bold; color: #0F172A; line-height: 1.2; }
    .metric-label { font-size: 13px; color: #64748B; margin-top: 5px; }
    .big-card { background: white; padding: 24px; border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); margin-bottom: 20px; border: 1px solid #E2E8F0; }
    .simple-table { width: 100%; border-collapse: collapse; text-align: left; font-size: 14px; margin-top: 10px; }
    .simple-table th { padding: 12px 8px; border-bottom: 1px solid #E2E8F0; color: #64748B; font-weight: normal; }
    .simple-table td { padding: 12px 8px; border-bottom: 1px solid #E2E8F0; color: #1E293B; }
    .section-title { font-size: 18px; font-weight: bold; color: #1E293B; margin-top: 30px; margin-bottom: 15px; border-left: 4px solid #2563EB; padding-left: 10px; }
    .scale-desc { background: #EFF6FF; color: #1D4ED8; padding: 10px 15px; border-radius: 6px; font-size: 14px; margin-bottom: 20px; }
</style>
""", unsafe_allow_html=True)

def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT, school TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS sections (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section_name TEXT, intro_text TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section_name TEXT, title TEXT, q_type TEXT, options TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, file_category TEXT, filename TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS global_texts (text_key TEXT, role TEXT, content TEXT, PRIMARY KEY (text_key, role))''')
    
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO users VALUES (?, ?, ?, ?)", [
            ("admin", "223322", "系统管理员", "课题组"),
            ("teacher", "223322", "中小学教师", "默认学校"),
            ("student", "223322", "学生", "默认学校")
        ])
    
    c.execute("SELECT COUNT(*) FROM sections")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO sections (role, section_name, intro_text) VALUES (?, ?, ?)", [
            ("中小学教师", "第一部分 基本情况", "请选择符合您实际情况的选项。"),
            ("中小学教师", "第二部分 成熟度情况", "请根据您的实际教学情况，对以下描述进行评价。1=非常不符合，5=非常符合。"),
            ("学生", "第一部分 数字化学习情况", "请根据你的真实感受，对以下描述进行评价。1=非常不符合，5=非常符合。")
        ])
    
    c.execute("SELECT COUNT(*) FROM global_texts")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO global_texts VALUES (?, ?, ?)", [
            ("intro", "中小学教师", "尊敬的老师：您好！为了解中小学教学数字化转型情况，特邀请您填写本问卷。"),
            ("intro", "学生", "亲爱的同学：你好！为了解中小学教学数字化转型情况，特邀请你填写本问卷。")
        ])
    
    conn.commit(); conn.close()
init_db()

if "login" not in st.session_state: st.session_state.login = False
if "page" not in st.session_state: st.session_state.page = "home"

# ================= 登录页 =================
if not st.session_state.login:
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("<div class='big-card' style='text-align:center;'><h3>账号登录</h3></div>", unsafe_allow_html=True)
        with st.form("login_form"):
            u = st.text_input("账号")
            p = st.text_input("密码", type="password")
            if st.form_submit_button("登录", use_container_width=True):
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                c.execute("SELECT role, school FROM users WHERE username=? AND password=?", (u, p))
                res = c.fetchone()
                conn.close()
                if res:
                    st.session_state.login, st.session_state.role, st.session_state.user, st.session_state.school = True, res[0], u, res[1]
                    st.rerun()
                else:
                    st.error("账号或密码错误")

# ================= 管理员后台 =================
elif st.session_state.role == "系统管理员":
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><div class='nav-text'>数字化转型评估系统</div><div class='nav-right'>管理端</div></div>", unsafe_allow_html=True)
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    tab1, tab2, tab3 = st.tabs(["题库与分区配置", "答卷明细", "账号管理"])

    with tab1:
        role_target = st.radio("选择配置身份", ["中小学教师", "学生"], horizontal=True)
        
        st.markdown("<div class='big-card'><h4>分区与提示语管理</h4><p style='color:#64748B;'>先在这里建立好大分区（如：第二部分 成熟度），并写好提示语。加题时直接选即可。</p>", unsafe_allow_html=True)
        
        conn = sqlite3.connect("eval_system.db")
        df_sec = pd.read_sql_query(f"SELECT section_name as 分区名称, intro_text as 提示语 FROM sections WHERE role='{role_target}'", conn)
        conn.close()
        
        if not df_sec.empty:
            st.dataframe(df_sec, use_container_width=True)
            
        with st.form("add_sec"):
            st.write("**新增分区**")
            c1, c2 = st.columns(2)
            new_sec_name = c1.text_input("分区名称 (如: 第二部分 成熟度)")
            new_sec_intro = c2.text_area("该分区的统一提示语 (如: 请打分1-5分)")
            if st.form_submit_button("保存分区"):
                if new_sec_name:
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    c.execute("INSERT INTO sections (role, section_name, intro_text) VALUES (?, ?, ?)", (role_target, new_sec_name, new_sec_intro))
                    conn.commit(); conn.close()
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("<div class='big-card'><h4>题库管理</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_q = pd.read_sql_query(f"SELECT id as 题号, section_name as 所属分区, title as 题干, q_type as 题型 FROM questions WHERE role='{role_target}' ORDER BY id", conn)
        c = conn.cursor()
        c.execute("SELECT section_name FROM sections WHERE role=?", (role_target,))
        sec_list = [row[0] for row in c.fetchall()]
        conn.close()
        
        if not df_q.empty:
            st.dataframe(df_q, use_container_width=True)
            
        with st.form("add_q"):
            st.write("**新增题目**")
            c1, c2 = st.columns(2)
            selected_sec = c1.selectbox("选择所属分区", sec_list if sec_list else ["请先去上方创建分区"])
            new_type = c2.selectbox("题型", ["单选题", "多选题", "量表题(1-5)", "填空题"])
            new_title = st.text_input("题干")
            new_opts = st.text_area("选项 (每行一个，量表题不需要填)")
            
            if st.form_submit_button("新增题目"):
                if new_title and selected_sec and selected_sec != "请先去上方创建分区":
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    c.execute("INSERT INTO questions (role, section_name, title, q_type, options) VALUES (?, ?, ?, ?, ?)", 
                              (role_target, selected_sec, new_title, new_type, new_opts))
                    conn.commit(); conn.close()
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    with tab2:
        st.write("答卷明细...")
    with tab3:
        st.write("账号管理...")

# ================= 普通用户答题端 =================
else:
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><div class='nav-text'>评估系统</div><div class='nav-right'>当前身份：{st.session_state.role}</div></div>", unsafe_allow_html=True)
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    if st.session_state.page == "home":
        st.markdown(f"<div class='big-card'><h2 style='text-align:center;'>评估系统</h2><p style='text-align:center;'>当前身份：{st.session_state.role}</p>", unsafe_allow_html=True)
        if st.button("开始填写问卷", use_container_width=True):
            st.session_state.page = "survey"
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    elif st.session_state.page == "survey":
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        c.execute("SELECT content FROM global_texts WHERE text_key='intro' AND role=?", (st.session_state.role,))
        intro = c.fetchone()
        intro = intro[0] if intro else ""
        
        c.execute("SELECT section_name, intro_text FROM sections WHERE role=?", (st.session_state.role,))
        sec_dict = dict(c.fetchall())
        
        qs = pd.read_sql_query("SELECT id, section_name, title, q_type, options FROM questions WHERE role=? ORDER BY id", conn, params=(st.session_state.role,))
        conn.close()

        st.markdown(f"<div class='big-card'><h3>评估问卷</h3><p style='color:#475569;'>{intro}</p></div>", unsafe_allow_html=True)
        
        if qs.empty:
            st.warning("暂无题目。")
        else:
            with st.form("survey"):
                answers = {}
                last_section = ""
                
                for _, row in qs.iterrows():
                    if row['section_name'] != last_section:
                        st.markdown(f"<div class='section-title'>{row['section_name']}</div>", unsafe_allow_html=True)
                        sec_intro = sec_dict.get(row['section_name'], "")
                        if sec_intro:
                            st.markdown(f"<div class='scale-desc'>{sec_intro}</div>", unsafe_allow_html=True)
                        last_section = row['section_name']
                        
                    st.markdown(f"<div class='big-card'><b>{row['title']}</b>", unsafe_allow_html=True)
                    opts = row['options'].split("\n") if row['options'] else []
                    
                    if row['q_type'] == '量表题(1-5)':
                        answers[row['id']] = st.radio("", ["1","2","3","4","5"], horizontal=True, key=f"q_{row['id']}", label_visibility="collapsed")
                    elif row['q_type'] == '单选题':
                        answers[row['id']] = st.radio("", opts, key=f"q_{row['id']}", label_visibility="collapsed")
                    elif row['q_type'] == '多选题':
                        answers[row['id']] = st.multiselect("", opts, key=f"q_{row['id']}", label_visibility="collapsed")
                    elif row['q_type'] == '填空题':
                        answers[row['id']] = st.text_input("", key=f"q_{row['id']}", label_visibility="collapsed")
                    st.markdown("</div>", unsafe_allow_html=True)
                
                if st.form_submit_button("提交问卷", use_container_width=True):
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    for q_id, ans in answers.items():
                        if not ans and row['q_type'] == '多选题': ans = ""
                        c.execute("INSERT INTO answers (username, school, role, q_id, answer, time) VALUES (?, ?, ?, ?, ?, ?)", 
                                  (st.session_state.user, st.session_state.school, st.session_state.role, q_id, str(ans), now))
                    conn.commit(); conn.close()
                    st.success("提交成功！")
                    st.session_state.page = "home"
                    st.rerun()
