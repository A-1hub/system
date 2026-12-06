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

# ================= 数据库初始化 =================
def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT, school TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS sections (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section_name TEXT, intro_text TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section_name TEXT, title TEXT, q_type TEXT, options TEXT, is_required INTEGER DEFAULT 1, status TEXT DEFAULT 'active')''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, region TEXT, contact TEXT, file_category TEXT, filename TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS external_links (role TEXT PRIMARY KEY, link TEXT, title TEXT, note TEXT, is_active INTEGER DEFAULT 1)''')
    
    c.execute("PRAGMA table_info(questions)")
    cols = [info[1] for info in c.fetchall()]
    if "status" not in cols: 
        c.execute("ALTER TABLE questions ADD COLUMN status TEXT DEFAULT 'active'")
        
    c.execute("PRAGMA table_info(external_links)")
    cols_link = [info[1] for info in c.fetchall()]
    if "is_active" not in cols_link: 
        c.execute("ALTER TABLE external_links ADD COLUMN is_active INTEGER DEFAULT 1")
    
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO users VALUES (?, ?, ?, ?)", [
            ("admin", "223322", "系统管理员", "课题组"),
            ("teacher", "223322", "中小学教师", "海南中学"),
            ("manager", "223322", "教学管理者", "海南中学"),
            ("student", "223322", "学生", "海南中学"),
            ("school", "223322", "负责人", "海南中学")
        ])
    conn.commit()
    conn.close()

init_db()

# ================= 注入高质感 CSS (绝不报错版) =================
st.markdown("""
<style>
    .custom-card { background-color: #ffffff; border-radius: 12px; padding: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); border: 1px solid #e0e0e0; margin-bottom: 15px; }
    .metric-title { font-size: 14px; color: #666; margin-bottom: 5px; }
    .metric-value { font-size: 32px; font-weight: bold; color: #333; }
    .level-tag { display: inline-block; padding: 5px 15px; border-radius: 20px; color: white; font-weight: bold; font-size: 14px; text-align: center; width: 100px; }
    .L5 { background-color: #008080; }
    .L4 { background-color: #1E90FF; }
    .L3 { background-color: #8A2BE2; }
    .L2 { background-color: #FF8C00; }
    .L1 { background-color: #DC143C; }
</style>
""", unsafe_allow_html=True)

# 状态管理
if "login" not in st.session_state: st.session_state.login = False
if "page" not in st.session_state: st.session_state.page = "home"
if "edit_sec" not in st.session_state: st.session_state.edit_sec = None
if "edit_q" not in st.session_state: st.session_state.edit_q = None
if "edit_u" not in st.session_state: st.session_state.edit_u = None
if "edit_link" not in st.session_state: st.session_state.edit_link = None

# ================= 登录页 =================
if not st.session_state.login:
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        st.title("账号登录")
        st.info("默认账号：admin / teacher / manager / student / school，密码均为 223322")
        with st.form("login_form"):
            u = st.text_input("账号")
            p = st.text_input("密码", type="password")
            if st.form_submit_button("登录", use_container_width=True):
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                sql = "SELECT role, school FROM users WHERE username=? AND password=?"
                c.execute(sql, (u, p))
                res = c.fetchone()
                conn.close()
                if res:
                    st.session_state.login = True
                    st.session_state.role = res[0]
                    st.session_state.user = u
                    st.session_state.school = res[1]
                    st.session_state.page = "home"
                    st.rerun()
                else:
                    st.error("账号或密码错误")

# ================= 管理员后台 =================
elif st.session_state.role == "系统管理员":
    st.sidebar.success("管理员控制台")
    if st.sidebar.button("退出登录"):
        st.session_state.clear()
        st.rerun()

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["总览看板", "答卷明细", "佐证材料", "题库管理", "账号管理", "门户与链接"])

    # 1. 极致总览看板（带质感回归）
    with tab1:
        st.subheader("数据总览")
        conn = sqlite3.connect("eval_system.db")
        df_ans = pd.read_sql_query("SELECT * FROM answers", conn)
        df_files = pd.read_sql_query("SELECT COUNT(*) as cnt FROM files", conn)
        conn.close()
        
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown(f'<div class="custom-card"><div class="metric-title">答卷总数</div><div class="metric-value">{len(df_ans)}</div></div>', unsafe_allow_html=True)
        with c2:
            st.markdown(f'<div class="custom-card"><div class="metric-title">覆盖学校数</div><div class="metric-value">{df_ans["school"].nunique() if not df_ans.empty else 0}</div></div>', unsafe_allow_html=True)
        with c3:
            st.markdown(f'<div class="custom-card"><div class="metric-title">材料文件数</div><div class="metric-value">{df_files["cnt"].iloc[0] if not df_files.empty else 0}</div></div>', unsafe_allow_html=True)
        with c4:
            st.markdown(f'<div class="custom-card"><div class="metric-title">待生成AI分析</div><div class="metric-value">0</div></div>', unsafe_allow_html=True)

        st.divider()
        
        col_stat, col_chart = st.columns([1, 1])
        with col_stat:
            st.subheader("分身份统计")
            stat_data = pd.DataFrame({
                "身份": ["中小学教师", "教学管理者", "学生"],
                "样本数": [len(df_ans[df_ans['role'] == '中小学教师']), len(df_ans[df_ans['role'] == '教学管理者']), len(df_ans[df_ans['role'] == '学生'])],
                "说明": ["问卷1", "问卷2", "问卷3"]
            })
            st.dataframe(stat_data, use_container_width=True, hide_index=True)
            
        with col_chart:
            st.subheader("成熟度等级分布")
            # 利用 html 标签实现彩色样式
            c_l5, c_bar5 = st.columns([2, 8])
            c_l5.markdown('<div class="level-tag L5">L5 引领期</div>', unsafe_allow_html=True)
            c_bar5.progress(100)
            
            c_l4, c_bar4 = st.columns([2, 8])
            c_l4.markdown('<div class="level-tag L4">L4 融合期</div>', unsafe_allow_html=True)
            c_bar4.progress(0)
            
            c_l3, c_bar3 = st.columns([2, 8])
            c_l3.markdown('<div class="level-tag L3">L3 规范期</div>', unsafe_allow_html=True)
            c_bar3.progress(0)

    # 2. 答卷明细
    with tab2:
        st.subheader("答卷明细")
        conn = sqlite3.connect("eval_system.db")
        sql = "SELECT a.school as 学校, a.role as 身份, q.title as 题目, a.answer as 回答, a.time as 提交时间 FROM answers a JOIN questions q ON a.q_id=q.id"
        df = pd.read_sql_query(sql, conn)
        conn.close()
        if not df.empty:
            st.dataframe(df, use_container_width=True)
            csv = df.to_csv(index=False).encode('utf-8-sig')
            st.download_button("导出当前结果 Excel", csv, "答卷明细.csv", "text/csv")
        else:
            st.info("暂无数据")

    # 3. 佐证材料
    with tab3:
        st.subheader("佐证材料提交记录")
        conn = sqlite3.connect("eval_system.db")
        sql = "SELECT username as 联系人, school as 学校, file_category as 分类, filename as 文件名, time as 提交时间 FROM files"
        df_f = pd.read_sql_query(sql, conn)
        conn.close()
        if not df_f.empty:
            st.dataframe(df_f, use_container_width=True)
        else:
            st.info("暂无材料提交")

    # 4. 题库管理
    with tab4:
        st.subheader("题库管理")
        role_target = st.radio("当前角色", ["中小学教师", "教学管理者", "学生"], horizontal=True)
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        st.write("**一、 分区与指导语**")
        c.execute("SELECT id, section_name, intro_text FROM sections WHERE role=?", (role_target,))
        for sec in c.fetchall():
            col1, col2, col3, col4 = st.columns([2, 4, 1, 1])
            col1.write(f"**{sec[1]}**")
            col2.write(sec[2] if sec[2] else "无提示语")
            if col3.button("编辑", key=f"edit_sec_{sec[0]}"):
                st.session_state.edit_sec = (sec[0], sec[1], sec[2])
                st.rerun()
            if col4.button("删除", key=f"del_sec_{sec[0]}"):
                sql = "DELETE FROM sections WHERE id=?"
                c.execute(sql, (sec[0],))
                conn.commit()
                st.rerun()

        if st.session_state.edit_sec:
            s_id, s_name, s_intro = st.session_state.edit_sec
            with st.form("edit_sec_form"):
                st.write("修改分区")
                ns = st.text_input("分区名称", value=s_name)
                ni = st.text_input("提示语", value=s_intro)
                if st.form_submit_button("保存"):
                    sql = "UPDATE sections SET section_name=?, intro_text=? WHERE id=?"
                    c.execute(sql, (ns, ni, s_id))
                    conn.commit()
                    st.session_state.edit_sec = None
                    st.rerun()

        with st.form("add_sec"):
            c1, c2 = st.columns(2)
            ns = c1.text_input("新建分区名称")
            ni = c2.text_input("提示语")
            if st.form_submit_button("添加分区"):
                if ns:
                    sql = "INSERT INTO sections (role, section_name, intro_text) VALUES (?, ?, ?)"
                    c.execute(sql, (role_target, ns, ni))
                    conn.commit()
                    st.rerun()

        st.divider()
        st.write("**二、 题目管理**")
        c.execute("SELECT id, section_name, title, q_type, options, status FROM questions WHERE role=?", (role_target,))
        for q in c.fetchall():
            col1, col2, col3, col4 = st.columns([1, 4, 1, 1])
            col1.write(f"**{q[1]}**")
            col2.write(q[2])
            if col3.button("编辑", key=f"edit_q_{q[0]}"):
                st.session_state.edit_q = q
                st.rerun()
            if col4.button("删除", key=f"del_q_{q[0]}"):
                sql = "DELETE FROM questions WHERE id=?"
                c.execute(sql, (q[0],))
                conn.commit()
                st.rerun()
                
        if st.session_state.edit_q:
            q_id, q_sec, q_title, q_type, q_opts, q_status = st.session_state.edit_q
            with st.form("edit_q_form"):
                st.write(f"修改题目 (ID: {q_id})")
                eq_sec = st.text_input("所属分区", value=q_sec)
                eq_title = st.text_input("题干", value=q_title)
                eq_type = st.selectbox("题型", ["单选题", "多选题", "量表题 (1-5)"], index=["单选题", "多选题", "量表题 (1-5)"].index(q_type) if q_type in ["单选题", "多选题", "量表题 (1-5)"] else 0)
                eq_opts = st.text_area("选项", value=q_opts if q_opts else "")
                if st.form_submit_button("保存修改"):
                    sql = "UPDATE questions SET section_name=?, title=?, q_type=?, options=? WHERE id=?"
                    c.execute(sql, (eq_sec, eq_title, eq_type, eq_opts, q_id))
                    conn.commit()
                    st.session_state.edit_q = None
                    st.rerun()

        with st.expander("新增题目"):
            with st.form("add_q_form"):
                q_sec = st.text_input("所属分区 (需与上方一致)")
                q_title = st.text_input("题干")
                q_type = st.selectbox("题型", ["单选题", "多选题", "量表题 (1-5)"])
                q_opts = st.text_area("选项 (每行一个，量表题无需填写)")
                if st.form_submit_button("添加题目"):
                    if q_title:
                        sql = "INSERT INTO questions (role, section_name, title, q_type, options) VALUES (?, ?, ?, ?, ?)"
                        c.execute(sql, (role_target, q_sec, q_title, q_type, q_opts))
                        conn.commit()
                        st.rerun()
        conn.close()

    # 5. 账号管理
    with tab5:
        st.subheader("账号管理")
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        c.execute("SELECT username, role, school FROM users")
        users = c.fetchall()
        for u in users:
            col1, col2, col3, col4 = st.columns([2, 3, 1, 1])
            col1.write(f"**{u[0]}**")
            col2.write(f"{u[1]} - {u[2]}")
            if col3.button("编辑", key=f"edit_u_{u[0]}"):
                st.session_state.edit_u = u
                st.rerun()
            if col4.button("删除", key=f"del_u_{u[0]}"):
