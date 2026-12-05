import streamlit as st
import sqlite3
import pandas as pd
import os
import json
from datetime import datetime
from openai import OpenAI

st.set_page_config(page_title="数字化转型评估系统", layout="wide")

ZHIPU_API_KEY = "68761e4162514cc69d7f81acaf52e3de.A0AckUSWD4MVhUB9" 

# ================= 顶级 UI 复刻 CSS =================
st.markdown("""
<style>
    .stApp { background-color: #F5F7FA; font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif; }
    .top-bar { background: white; padding: 12px 24px; border-radius: 8px; display: flex; align-items: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 20px; }
    .logo-box { background: #1D4ED8; color: white; font-weight: bold; padding: 6px 12px; border-radius: 6px; margin-right: 15px; font-size: 16px; }
    .nav-text { font-size: 16px; font-weight: bold; color: #1E293B; }
    .nav-right { margin-left: auto; color: #64748B; font-size: 14px; }
    .metric-card { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); margin-bottom: 15px; border: 1px solid #F1F5F9; }
    .metric-value { font-size: 28px; font-weight: bold; color: #0F172A; line-height: 1.2; }
    .metric-label { font-size: 13px; color: #64748B; margin-top: 5px; }
    .big-card { background: white; padding: 24px; border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); margin-bottom: 20px; border: 1px solid #E2E8F0; }
    div[role="radiogroup"] { display: flex; gap: 10px; margin-bottom: 15px; flex-wrap: wrap; }
    div[role="radiogroup"] > label { background: white; border: 1px solid #CBD5E1; border-radius: 8px; padding: 15px 20px; text-align: center; cursor: pointer; min-width: 70px; transition: all 0.2s; }
    div[role="radiogroup"] > label:hover { border-color: #2563EB; }
    div[role="radiogroup"] > label[data-checked="true"] { background: #EFF6FF; border-color: #2563EB; color: #2563EB; font-weight: bold; }
    div[role="radiogroup"] > label > div:first-child { display: none; }
    .dim-tag { background: #E0E7FF; color: #4338CA; font-size: 12px; padding: 2px 8px; border-radius: 10px; margin-left: 8px; }
    .circle-score { width: 100px; height: 100px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: conic-gradient(#0F766E 85%, #E2E8F0 0); margin-bottom: 15px; }
    .circle-inner { width: 80px; height: 80px; background: white; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center; }
    .circle-score-num { font-size: 28px; font-weight: bold; color: #0F766E; line-height: 1; }
    .progress-bg { background: #E2E8F0; height: 12px; border-radius: 6px; width: 100%; margin-top: 5px; }
    .progress-fill { background: #2563EB; height: 100%; border-radius: 6px; }
    .simple-table { width: 100%; border-collapse: collapse; text-align: left; font-size: 14px; margin-top: 10px; }
    .simple-table th { padding: 12px 8px; border-bottom: 1px solid #E2E8F0; color: #64748B; font-weight: normal; }
    .simple-table td { padding: 12px 8px; border-bottom: 1px solid #E2E8F0; color: #1E293B; }
</style>
""", unsafe_allow_html=True)

# ================= 数据库初始化（绝对纯净，强制抹杀旧账号） =================
def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT, school TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, dimension TEXT, title TEXT, q_type TEXT, options TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, filename TEXT, filepath TEXT, time TEXT)''')
    
    # 🔥 强制清空旧账号表和题库表，彻底消灭所有密码为 1 的幽灵账号
    c.execute("DELETE FROM users")
    c.execute("DELETE FROM questions")
    
    # 写入唯一默认管理员
    c.execute("INSERT INTO users VALUES ('admin', '223322', '系统管理员', '课题组')")
    
    conn.commit(); conn.close()
init_db()

# ================= 状态初始化 =================
if "login" not in st.session_state: st.session_state.login = False
if "page" not in st.session_state: st.session_state.page = "home"

# ================= 登录页 =================
if not st.session_state.login:
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("<div class='big-card' style='text-align:center;'><h3>账号登录</h3><p style='color:gray;'>请使用课题组发放的账号登录</p></div>", unsafe_allow_html=True)
        u = st.text_input("账号")
        p = st.text_input("密码", type="password")
        if st.button("登录", use_container_width=True):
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
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><div class='nav-text'>中小学教学数字化转型成熟度评估系统</div><div class='nav-right'>管理端 | 课题组</div></div>", unsafe_allow_html=True)
    
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["总览看板", "答卷明细", "佐证材料", "题库管理", "账号管理", "导入答卷"])

    # 1. 总览看板
    with tab1:
        conn = sqlite3.connect("eval_system.db")
        df_ans = pd.read_sql_query("SELECT * FROM answers", conn)
        df_files = pd.read_sql_query("SELECT COUNT(*) as cnt FROM files", conn)
        conn.close()
        
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"<div class='metric-card'><div class='metric-value'>{len(df_ans) if not df_ans.empty else 0}</div><div class='metric-label'>答卷总数</div></div>", unsafe_allow_html=True)
            st.markdown(f"<div class='metric-card'><div class='metric-value'>{df_files['cnt'].iloc[0]}</div><div class='metric-label'>材料文件数</div></div>", unsafe_allow_html=True)
        with c2:
            st.markdown(f"<div class='metric-card'><div class='metric-value'>{df_ans['school'].nunique() if not df_ans.empty else 0}</div><div class='metric-label'>覆盖学校数</div></div>", unsafe_allow_html=True)
            st.markdown(f"<div class='metric-card'><div class='metric-value' style='color:#DC2626;'>0</div><div class='metric-label'>待生成AI分析</div></div>", unsafe_allow_html=True)

        st.markdown("""
        <div class='big-card'>
            <h4>分身份统计</h4>
            <table class='simple-table'>
                <tr><th>身份</th><th>样本数</th><th>平均综合得分</th><th>说明</th></tr>
                <tr><td>中小学教师</td><td>0</td><td>0.0</td><td>问卷1（教师版）</td></tr>
            </table>
            <div style='margin-top:20px;'>
                <div style='font-weight:bold; margin-bottom:10px;'>成熟度等级分布</div>
                <div style='display:flex; align-items:center; margin-bottom:8px;'>
                    <div style='background:#0F766E; color:white; padding:2px 10px; border-radius:10px; font-size:12px; width:80px; text-align:center;'>L5 引领期</div>
                    <div class='progress-bg' style='margin:0 10px; flex-grow:1;'><div class='progress-fill' style='width:0%; background:#0F766E;'></div></div>
                    <span style='font-size:12px;'>0 份</span>
                </div>
                <div style='display:flex; align-items:center; margin-bottom:8px;'>
                    <div style='background:#2563EB; color:white; padding:2px 10px; border-radius:10px; font-size:12px; width:80px; text-align:center;'>L4 融合期</div>
                    <div
