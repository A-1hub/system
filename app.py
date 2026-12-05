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

# ================= 极简高质感 UI =================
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

# ================= 数据库初始化 =================
def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT, school TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS sections (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section_name TEXT, intro_text TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section_name TEXT, title TEXT, q_type TEXT, options TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, file_category TEXT, filename TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS external_links (role TEXT PRIMARY KEY, link TEXT)''')
    
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO users VALUES (?, ?, ?, ?)", [
            ("admin", "223322", "系统管理员", "课题组"),
            ("teacher", "223322", "中小学教师", "海南中学"),
            ("manager", "223322", "教学管理者", "海南中学"),
            ("student", "223322", "学生", "海南中学"),
            ("school", "223322", "负责人", "海南中学")
        ])
    
    c.execute("SELECT COUNT(*) FROM sections")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO sections (role, section_name, intro_text) VALUES (?, ?, ?)", [
            ("中小学教师", "第一部分 基本情况", "请选择符合您实际情况的选项。"),
            ("中小学教师", "第二部分 成熟度情况", "请根据您的教学实际情况，对以下描述进行评价。1=非常不符合，5=非常符合。")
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

# ================= 管理员后台（全功能复原） =================
elif st.session_state.role == "系统管理员":
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><div class='nav-text'>数字化转型评估系统</div><div class='nav-right'>管理端 | 课题组</div></div>", unsafe_allow_html=True)
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["总览看板", "答卷明细", "佐证材料", "题库与分区管理", "账号管理", "导入答卷/材料"])

    with tab1:
        conn = sqlite3.connect("eval_system.db")
        df_ans = pd.read_sql_query("SELECT * FROM answers", conn)
        df_files = pd.read_sql_query("SELECT COUNT(*) as cnt FROM files", conn)
        conn.close()
        
        c1, c2, c3, c4 = st.columns(4)
        c1.markdown(f"<div class='metric-card'><div class='metric-value'>{len(df_ans)}</div><div class='metric-label'>答卷总数</div></div>", unsafe_allow_html=True)
        c2.markdown(f"<div class='metric-card'><div class='metric-value'>{df_ans['school'].nunique() if not df_ans.empty else 0}</div><div class='metric-label'>覆盖学校数</div></div>", unsafe_allow_html=True)
        c3.markdown(f"<div class='metric-card'><div class='metric-value'>{df_files['cnt'].iloc[0]}</div><div class='metric-label'>材料文件数</div></div>", unsafe_allow_html=True)
        c4.markdown(f"<div class='metric-card'><div class='metric-value'>0</div><div class='metric-label'>待生成AI分析</div></div>", unsafe_allow_html=True)
        
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("""
        <div class='big-card'>
            <h4 style='margin-top:0;'>分身份统计</h4>
            <table class='simple-table'>
                <tr><th>身份</th><th>样本数</th><th>平均综合得分</th><th>说明</th></tr>
                <tr><td>中小学教师</td><td>0</td><td>0.0</td><td>问卷1（教师版）</td></tr>
                <tr><td>教学管理者</td><td>0</td><td>0.0</td><td>问卷2（管理者版）</td></tr>
                <tr><td>学生</td><td>0</td><td>0.0</td><td>问卷3（学生版）</td></tr>
            </table>
        </div>
        """, unsafe_allow_html=True)

    with tab2:
        st.markdown("<div class='big-card'><h4>答卷明细</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df = pd.read_sql_query("SELECT a.school as 学校, a.role as 身份, q.title as 题目, a.answer as 回答, a.time as 提交时间 FROM answers a JOIN questions q ON a.q_id=q.id", conn)
        conn.close()
        if not df.empty:
            st.dataframe(df, use_container_width=True)
            csv = df.to_csv(index=False).encode('utf-8-sig')
            st.download_button("导出当前结果 Excel", csv, "答卷明细.csv", "text/csv")
        else:
            st.info("暂无数据")
        st.markdown("</div>", unsafe_allow_html=True)

    with tab3:
        st.markdown("<div class='big-card'><h4>佐证材料提交记录</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_f = pd.read_sql_query("SELECT school as 学校, file_category as 材料类别, filename as 文件名, time as 提交时间 FROM files", conn)
        conn.close()
        if not df_f.empty:
            st.dataframe(df_f, use_container_width=True)
        else:
            st.info("暂无材料提交")
        st.markdown("</div>", unsafe_allow_html=True)

    with tab4:
        role_target = st.radio("选择配置身份", ["中小学教师", "教学管理者", "学生"], horizontal=True)
        
        # 分区管理
        st.markdown("<div class='big-card'><h4>第一步：分区与提示语管理</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_sec = pd.read_sql_query(f"SELECT section_name as 分区名称, intro_text as 提示语 FROM sections WHERE role='{role_target}'", conn)
        conn.close()
        if not df_sec.empty: st.dataframe(df_sec, use_container_width=True)
            
        with st.form("add_sec"):
            c1, c2 = st.columns(2)
            new_sec_name = c1.text_input("新增分区名称 (如: 第二部分 成熟度)")
            new_sec_intro = c2.text_area("该分区的统一提示语 (如: 请打分1-5分)")
            if st.form_submit_button("保存分区"):
                if new_sec_name:
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    c.execute("INSERT INTO sections (role, section_name, intro_text) VALUES (?, ?, ?)", (role_target, new_sec_name, new_sec_intro))
                    conn.commit(); conn.close()
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

        # 题库管理
        st.markdown("<div class='big-card'><h4>第二步：题库管理</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_q = pd.read_sql_query(f"SELECT id as 题号, section_name as 所属分区, title as 题干, q_type as 题型 FROM questions WHERE role='{role_target}' ORDER BY id", conn)
        c = conn.cursor()
        c.execute("SELECT section_name FROM sections WHERE role=?", (role_target,))
        sec_list = [row[0] for row in c.fetchall()]
        conn.close()
        
        if not df_q.empty: st.dataframe(df_q, use_container_width=True)
            
        with st.form("add_q"):
            c1, c2 = st.columns(2)
            # 这里下拉选刚才配置好的分区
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

    with tab5:
        st.markdown("<div class='big-card'><h4>账号管理</h4>", unsafe_allow_html=True)
        with st.form("add_user"):
            c1, c2 = st.columns(2)
            u_name = c1.text_input("账号")
            u_pwd = c2.text_input("密码 (默认223322)", value="223322")
            u_role = st.selectbox("身份", ["中小学教师", "教学管理者", "学生", "负责人"])
            u_school = st.text_input("学校")
            if st.form_submit_button("创建账号"):
                if u_name:
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    try:
                        c.execute("INSERT INTO users VALUES (?, ?, ?, ?)", (u_name, u_pwd, u_role, u_school))
                        conn.commit(); st.success("创建成功")
                    except: st.error("账号已存在")
                    conn.close(); st.rerun()
        
        st.divider()
        conn = sqlite3.connect("eval_system.db")
        df_all_u = pd.read_sql_query("SELECT username as 账号, role as 身份, school as 学校 FROM users", conn)
        conn.close()
        st.dataframe(df_all_u, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with tab6:
        st.markdown("<div class='big-card'><h4>外部问卷链接配置</h4>", unsafe_allow_html=True)
        role_link = st.selectbox("配置角色", ["中小学教师", "教学管理者", "学生", "负责人"])
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        c.execute("SELECT link FROM external_links WHERE role=?", (role_link,))
        current_link = c.fetchone()
        current_link = current_link[0] if current_link else ""
        conn.close()

        new_link = st.text_input("问卷星链接 (URL)", value=current_link)
        if st.button("保存外部链接"):
            conn = sqlite3.connect("eval_system.db")
            c = conn.cursor()
            c.execute("INSERT OR REPLACE INTO external_links (role, link) VALUES (?, ?)", (role_link, new_link))
            conn.commit(); conn.close()
            st.success("外部链接已保存！")
        st.markdown("</div>", unsafe_allow_html=True)

# ================= 普通用户答题端 =================
else:
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><div class='nav-text'>评估系统</div><div class='nav-right'>当前身份：{st.session_state.role}</div></div>", unsafe_allow_html=True)
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    if st.session_state.page == "home":
        st.markdown(f"<div class='big-card'><h2 style='text-align:center;'>评估系统</h2><p style='text-align:center;'>当前身份：{st.session_state.role}</p>", unsafe_allow_html=True)
        
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        c.execute("SELECT link FROM external_links WHERE role=?", (st.session_state.role,))
        ext_link_res = c.fetchone()
        ext_link = ext_link_res[0] if ext_link_res else ""
        conn.close()

        c1, c2 = st.columns(2)
        if st.session_state.role == "负责人":
            if c1.button("提交佐证材料", use_container_width=True): st.session_state.page = "upload"; st.rerun()
        else:
            if ext_link and ext_link.startswith("http"):
                st.markdown(f'<a href="{ext_link}" target="_blank"><button style="width:100%; height:50px; background-color:#2563EB; color:white; border:none; border-radius:8px; font-size:16px; margin-bottom:20px;">前往填写正式问卷 (问卷星)</button></a>', unsafe_allow_html=True)
            if c1.button("使用系统自带问卷填写", use_container_width=True): st.session_state.page = "survey"; st.rerun()
            if c2.button("我的答卷与结果", use_container_width=True): st.session_state.page = "result"; st.rerun()
        
        st.markdown("</div>", unsafe_allow_html=True)

    elif st.session_state.page == "upload":
        st.markdown("<div class='big-card'><h4>佐证材料提交</h4>", unsafe_allow_html=True)
        categories = ["1. 转型规划文本", "2. 实施方案与任务分解表", "3. 监测报告", "4. 网络环境", "5. 教学空间", "6. 设备台账", "7. 运维制度", "8. 数据采集", "9. 数据安全", "10. 弹性排课"]
        with st.form("upload_materials"):
            uploaded_files = {}
            for cat in categories:
                st.markdown(f"**{cat}**")
                uploaded_files[cat] = st.file_uploader(f"上传 {cat}", key=f"upload_{cat}")
            if st.form_submit_button("提交全部材料"):
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                count = 0
                for cat, file in uploaded_files.items():
                    if file is not None:
                        c.execute("INSERT INTO files (username, school, file_category, filename, time) VALUES (?, ?, ?, ?, ?)", (st.session_state.user, st.session_state.school, cat, file.name, now))
                        count += 1
                conn.commit(); conn.close()
                if count > 0: st.success(f"成功提交 {count} 份材料！")
                else: st.warning("没有选择文件")
        st.markdown("</div>", unsafe_allow_html=True)

    elif st.session_state.page == "survey":
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        c.execute("SELECT section_name, intro_text FROM sections WHERE role=?", (st.session_state.role,))
        sec_dict = dict(c.fetchall())
        qs = pd.read_sql_query("SELECT id, section_name, title, q_type, options FROM questions WHERE role=? ORDER BY id", conn, params=(st.session_state.role,))
        conn.close()

        st.markdown(f"<div class='big-card'><h3>评估问卷</h3></div>", unsafe_allow_html=True)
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
                        c.execute("INSERT INTO answers (username, school, role, q_id, answer, time) VALUES (?, ?, ?, ?, ?, ?)", (st.session_state.user, st.session_state.school, st.session_state.role, q_id, str(ans), now))
                    conn.commit(); conn.close()
                    st.success("提交成功！")
                    st.session_state.page = "home"
                    st.rerun()

    elif st.session_state.page == "result":
        st.markdown("<div class='big-card'><h4>评估结果</h4><p>您的答卷已提交至后台。</p>", unsafe_allow_html=True)
        if st.button("返回首页"): st.session_state.page="home"; st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
