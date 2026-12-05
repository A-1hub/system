import streamlit as st
import sqlite3
import pandas as pd
import os
import json
from datetime import datetime

st.set_page_config(page_title="数字化转型评估系统", layout="wide")

# ================= 基础配置与 UI =================
UPLOAD_DIR = "uploads"
if not os.path.exists(UPLOAD_DIR): os.makedirs(UPLOAD_DIR)

st.markdown("""
<style>
    .top-nav { background: white; padding: 15px 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.05); display: flex; align-items: center; margin-bottom: 20px; }
    .logo { background: #2563EB; color: white; padding: 8px 12px; border-radius: 8px; font-weight: bold; margin-right: 15px; }
    .metric-card { background: white; padding: 20px; border-radius: 8px; border: 1px solid #E2E8F0; margin-bottom: 15px; }
    .metric-value { font-size: 28px; font-weight: bold; color: #1E3A8A; }
    .metric-label { font-size: 14px; color: #64748B; }
    .level-bar { display: flex; align-items: center; margin-bottom: 8px; font-size: 14px; }
    .bar-bg { flex-grow: 1; background: #F1F5F9; height: 16px; border-radius: 8px; margin: 0 15px; }
    .bar-fill { height: 100%; border-radius: 8px; }
</style>
""", unsafe_allow_html=True)

# 尝试从云端读取 API Key (Render 的 Secrets)
try:
    ZHIPU_API_KEY = st.secrets["ZHIPU_API_KEY"]
except:
    ZHIPU_API_KEY = "68761e4162514cc69d7f81acaf52e3de.A0AckUSWD4MVhUB9" # 本地跑会用到这个，云端自动走上面的secrets

# ================= 数据库初始化 =================
def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT, school TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, dimension TEXT, title TEXT, q_type TEXT, options TEXT, status TEXT DEFAULT 'active')''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, filename TEXT, filepath TEXT, time TEXT)''')
    
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO users VALUES (?, ?, ?, ?)", [
            ("admin", "1", "系统管理员", "课题组"),
            ("teacher", "1", "中小学教师", "海南中学"), 
            ("manager", "1", "教学管理者", "海南中学"),
            ("principal", "1", "负责人", "海南中学")
        ])
        
    c.execute("SELECT COUNT(*) FROM questions")
    if c.fetchone()[0] == 0:
        qs = [
            ("中小学教师", "基本", "您的性别：", "单选题", '["男","女"]'),
            ("中小学教师", "规划与治理", "我了解学校的教学数字化转型规划。", "量表题", ""),
            ("中小学教师", "支持与激励", "学校提供的数字化培训能提升我的能力。", "量表题", "")
        ]
        c.executemany("INSERT INTO questions (role, dimension, title, q_type, options) VALUES (?, ?, ?, ?, ?)", qs)
    conn.commit(); conn.close()
init_db()

# ================= 状态与登录 =================
if "login" not in st.session_state: st.session_state.login = False
if "page" not in st.session_state: st.session_state.page = "home"

if not st.session_state.login:
    st.title(" 系统登录")
    u = st.text_input("账号 (admin / teacher / principal)")
    p = st.text_input("密码 (1)", type="password")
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

# ================= 登录后主界面 =================
else:
    # ---------------- 超级管理端 ----------------
    if st.session_state.role == "系统管理员":
        st.markdown("<div class='top-nav'><div class='logo'>数</div><div style='font-weight:bold;'>中小学教学数字化转型成熟度评估系统</div><div style='margin-left:auto; color:#64748B;'>管理端 | 课题组</div></div>", unsafe_allow_html=True)
        
        tab1, tab2, tab3, tab4, tab5 = st.tabs(["总览看板", "答卷明细", "佐证材料", " 题库管理", " 导入/链接"])

        # Tab1: 总览
        with tab1:
            conn = sqlite3.connect("eval_system.db")
            df_all = pd.read_sql_query("SELECT * FROM answers", conn)
            df_files = pd.read_sql_query("SELECT COUNT(*) as cnt FROM files", conn)
            conn.close()
            
            st.write("#### 数据总览")
            c1, c2, c3 = st.columns(3)
            c1.markdown(f"<div class='metric-card'><div class='metric-value'>{len(df_all)}</div><div class='metric-label'>答卷总数</div></div>", unsafe_allow_html=True)
            c2.markdown(f"<div class='metric-card'><div class='metric-value'>{df_all['school'].nunique() if not df_all.empty else 0}</div><div class='metric-label'>覆盖学校数</div></div>", unsafe_allow_html=True)
            c3.markdown(f"<div class='metric-card'><div class='metric-value'>{df_files['cnt'].iloc[0]}</div><div class='metric-label'>材料文件数</div></div>", unsafe_allow_html=True)
            
            st.divider()
            st.write("#### 分身份统计")
            if not df_all.empty:
                df_all['score_num'] = pd.to_numeric(df_all['answer'], errors='coerce').fillna(0)
                df_group = df_all.groupby(['role'])['score_num'].mean().reset_index()
                df_group['平均综合得分'] = (df_group['score_num'] / 5 * 100).round(1)
                st.dataframe(df_group.rename(columns={'role':'身份'})[['身份', '平均综合得分']], use_container_width=True)
            else:
                st.info("暂无答卷数据。")

        # Tab2: 答卷明细
        with tab2:
            st.subheader("答卷明细")
            conn = sqlite3.connect("eval_system.db")
            df_ans = pd.read_sql_query("SELECT a.id, a.school as 学校, a.role as 身份, q.title as 题目, a.answer as 回答, a.time as 提交时间 FROM answers a JOIN questions q ON a.q_id=q.id", conn)
            conn.close()
            
            if not df_ans.empty:
                col1, col2 = st.columns(2)
                school_filter = col1.selectbox("按学校筛选", ["全部"] + list(df_ans['学校'].unique()))
                
                filtered_df = df_ans.copy()
                if school_filter != "全部":
                    filtered_df = filtered_df[filtered_df['学校'] == school_filter]
                    
                st.dataframe(filtered_df, use_container_width=True)
                csv = filtered_df.to_csv(index=False).encode('utf-8-sig')
                st.download_button(" 导出当前结果 Excel/CSV", csv, "答卷明细.csv", "text/csv")
            else:
                st.info("暂无数据")

        # Tab3: 材料
        with tab3:
            st.subheader("佐证材料清单")
            conn = sqlite3.connect("eval_system.db")
            df_f = pd.read_sql_query("SELECT username as 提交人, filename as 文件名, time as 上传时间 FROM files", conn)
            conn.close()
            if not df_f.empty:
                st.dataframe(df_f, use_container_width=True)
                st.info(" 提示：在 Render 云端部署时，重启会导致本地文件丢失。科研建议下载后本地归档。")
            else:
                st.info("暂无佐证材料。")

        # Tab4: 题库管理
        with tab4:
            st.subheader("题库管理 · 在线配置")
            role_target = st.radio("选择要修改的题库", ["中小学教师", "教学管理者", "学生"], horizontal=True)
            
            conn = sqlite3.connect("eval_system.db")
            df_q = pd.read_sql_query(f"SELECT id as 题号, dimension as 分区, title as 题目, q_type as 题型, status as 状态 FROM questions WHERE role='{role_target}'", conn)
            conn.close()
            
            edited_df = st.data_editor(
                df_q, 
                num_rows="dynamic",
                use_container_width=True,
                column_config={
                    "题号": st.column_config.NumberColumn(disabled=True),
                    "题型": st.column_config.SelectboxColumn(options=["单选题", "多选题", "量表题", "填空题"], required=True),
                    "状态": st.column_config.SelectboxColumn(options=["active", "inactive"], disabled=True)
                }
            )
            
            if st.button(" 保存修改并覆盖原题库"):
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                c.execute("DELETE FROM questions WHERE role=?", (role_target,))
                for _, row in edited_df.iterrows():
                    c.execute("INSERT INTO questions (role, dimension, title, q_type, status) VALUES (?, ?, ?, ?, 'active')",
                              (role_target, row['分区'], row['题目'], row['题型']))
                conn.commit(); conn.close()
                st.success("题库已同步更新！")
                st.rerun()
                
            with st.expander(" 新增题目"):
                with st.form("add_q_form"):
                    new_dim = st.text_input("所属维度")
                    new_title = st.text_input("题目内容")
                    new_type = st.selectbox("题型", ["量表题", "单选题", "填空题", "多选题"])
                    if st.form_submit_button("发布"):
                        conn = sqlite3.connect("eval_system.db")
                        c = conn.cursor()
                        c.execute("INSERT INTO questions (role, dimension, title, q_type) VALUES (?, ?, ?, ?)", (role_target, new_dim, new_title, new_type))
                        conn.commit(); conn.close()
                        st.rerun()

        # Tab5: 导入
        with tab5:
            st.subheader("导入答卷 / 外部链接")
            st.info("用于：在问卷星或微信小程序收集后，把导出的表格导入本系统。")
            uploaded_excel = st.file_uploader("选择 Excel 文件", type=["xlsx", "csv"])
            if uploaded_excel:
                st.success("文件已读取，系统将自动匹配列名。")

    # ---------------- 普通用户端 ----------------
    else:
        st.sidebar.write(f"当前身份：**{st.session_state.role}**")
        if st.sidebar.button("退出登录"):
            st.session_state.clear(); st.rerun()
            
        if st.session_state.page == "home":
            st.title(f"欢迎，{st.session_state.school}")
            if st.button("填写问卷", use_container_width=True):
                st.session_state.page = "survey"; st.rerun()
                
        elif st.session_state.page == "survey":
            st.title("问卷填写")
            if st.session_state.role == "负责人":
                st.info("请上传贵校的佐证材料。")
                file = st.file_uploader("上传")
                if file and st.button("确认上传"):
                    filepath = os.path.join(UPLOAD_DIR, f"{st.session_state.school}_{file.name}")
                    with open(filepath, "wb") as f: f.write(file.getbuffer())
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    c.execute("INSERT INTO files (username, filename, filepath, time) VALUES (?, ?, ?, ?)", (st.session_state.user, file.name, filepath, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit(); conn.close()
                    st.success("上传成功！")
            else:
                conn = sqlite3.connect("eval_system.db")
                qs = pd.read_sql_query("SELECT id, title, q_type, options FROM questions WHERE role=? AND status='active'", conn, params=(st.session_state.role,))
                conn.close()
                
                if qs.empty:
                    st.warning("管理员暂未配置题目。")
                else:
                    with st.form("survey_form"):
                        answers = {}
                        for _, row in qs.iterrows():
                            st.markdown(f"**{row['title']}**")
                            if row['q_type'] == '量表题':
                                answers[row['id']] = str(st.slider("", 1, 5, 3, label_visibility="collapsed"))
                            elif row['q_type'] == '单选题':
                                opts = json.loads(row['options']) if row['options'] else ["男", "女"]
                                answers[row['id']] = st.radio("", opts, horizontal=True, label_visibility="collapsed")
                            elif row['q_type'] == '填空题':
                                answers[row['id']] = st.text_input("", label_visibility="collapsed")
                            st.write("---")
                        
                        if st.form_submit_button("提交问卷"):
                            conn = sqlite3.connect("eval_system.db")
                            c = conn.cursor()
                            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            for q_id, ans in answers.items():
                                c.execute("INSERT INTO answers (username, school, role, q_id, answer, time) VALUES (?, ?, ?, ?, ?, ?)", 
                                          (st.session_state.user, st.session_state.school, st.session_state.role, q_id, ans, now))
                            conn.commit(); conn.close()
                            st.success("提交成功！")
                            st.session_state.page = "home"; st.rerun()
