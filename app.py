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

# ================= 全局外观设置 =================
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
    .section-title { font-size: 18px; font-weight: bold; color: #1E293B; margin-top: 30px; margin-bottom: 15px; border-left: 4px solid #2563EB; padding-left: 10px; }
    .scale-desc { background: #EFF6FF; color: #1D4ED8; padding: 10px 15px; border-radius: 6px; font-size: 14px; margin-bottom: 20px; }
    div[role="radiogroup"] { display: flex; gap: 10px; margin-bottom: 15px; flex-wrap: wrap; }
    div[role="radiogroup"] > label { background: white; border: 1px solid #CBD5E1; border-radius: 8px; padding: 12px 20px; text-align: center; cursor: pointer; min-width: 80px;}
    div[role="radiogroup"] > label[data-checked="true"] { background: #EFF6FF; border-color: #2563EB; color: #2563EB; font-weight: bold; }
    div[role="radiogroup"] > label > div:first-child { display: none; }
</style>
""", unsafe_allow_html=True)

# ================= 数据库初始化 =================
def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT, school TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS sections (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section_name TEXT, intro_text TEXT)''')
    # 题库表增加 status 字段：active/inactive
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section_name TEXT, title TEXT, q_type TEXT, options TEXT, is_required INTEGER DEFAULT 1, status TEXT DEFAULT 'active')''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, region TEXT, contact TEXT, file_category TEXT, filename TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS external_links (role TEXT PRIMARY KEY, link TEXT, title TEXT, note TEXT)''')
    
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO users VALUES (?, ?, ?, ?)", [
            ("admin", "223322", "系统管理员", "课题组"),
            ("teacher", "223322", "中小学教师", "海南中学"),
            ("manager", "223322", "教学管理者", "海南中学"),
            ("student", "223322", "学生", "海南中学"),
            ("school", "223322", "负责人", "海南中学")
        ])
    conn.commit(); conn.close()
init_db()

# 状态管理
for key in ["login", "edit_sec", "edit_q", "edit_u", "edit_link"]:
    if key not in st.session_state: st.session_state[key] = None if key != "login" else False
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
        with st.expander("默认账号（密码均为223322）"):
            st.info("管理员：admin\n教师：teacher\n管理者：manager\n学生：student\n负责人：school")

# ================= 管理员后台 =================
elif st.session_state.role == "系统管理员":
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><div class='nav-text'>中小学教学数字化转型评估系统</div><div class='nav-right'>管理端 | 课题组</div></div>", unsafe_allow_html=True)
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["总览看板", "答卷明细", "佐证材料", "题库管理", "账号管理", "门户与链接"])

    # ============ 1. 总览看板 ============
    with tab1:
        conn = sqlite3.connect("eval_system.db")
        df_ans = pd.read_sql_query("SELECT * FROM answers", conn)
        df_files = pd.read_sql_query("SELECT COUNT(*) as cnt FROM files", conn)
        conn.close()
        
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"<div class='metric-card'><div class='metric-value'>{len(df_ans)}</div><div class='metric-label'>答卷总数</div></div>", unsafe_allow_html=True)
            st.markdown(f"<div class='metric-card'><div class='metric-value'>{df_files['cnt'].iloc[0]}</div><div class='metric-label'>材料文件数</div></div>", unsafe_allow_html=True)
        with c2:
            st.markdown(f"<div class='metric-card'><div class='metric-value'>0</div><div class='metric-label'>学校材料批次数</div></div>", unsafe_allow_html=True)
            st.markdown(f"<div class='metric-card'><div class='metric-value'>{df_ans['school'].nunique() if not df_ans.empty else 0}</div><div class='metric-label'>覆盖学校数</div></div>", unsafe_allow_html=True)
        
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("<div class='big-card'><h4>分身份统计</h4>", unsafe_allow_html=True)
        stat_data = pd.DataFrame({
            "身份": ["中小学教师", "教学管理者", "学生"],
            "样本数": [len(df_ans[df_ans['role'] == '中小学教师']), len(df_ans[df_ans['role'] == '教学管理者']), len(df_ans[df_ans['role'] == '学生'])],
            "说明": ["问卷1（教师版）", "问卷2（管理者版）", "问卷3（学生版）"]
        })
        st.dataframe(stat_data, use_container_width=True, hide_index=True)
        st.markdown("</div>", unsafe_allow_html=True)
        
        st.markdown("<div class='big-card'><h4>成熟度等级分布</h4>", unsafe_allow_html=True)
        st.write("L5 引领期")
        st.progress(100)
        st.write("L4 融合期")
        st.progress(0)
        st.write("L3 规范期")
        st.progress(0)
        st.markdown("</div>", unsafe_allow_html=True)

    # ============ 2. 答卷明细 ============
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
            st.info("没有符合条件的答卷")
        st.markdown("</div>", unsafe_allow_html=True)

    # ============ 3. 佐证材料 ============
    with tab3:
        st.markdown("<div class='big-card'><h4>佐证材料提交记录</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_f = pd.read_sql_query("SELECT username as 联系人, school as 学校, region as 地区, filename as 文件名, time as 提交时间 FROM files", conn)
        conn.close()
        if not df_f.empty:
            st.dataframe(df_f, use_container_width=True)
        else:
            st.info("暂无材料提交")
        st.markdown("</div>", unsafe_allow_html=True)

    # ============ 4. 题库管理 ============
    with tab4:
        st.markdown("<div class='big-card'><h4>题库管理</h4>", unsafe_allow_html=True)
        role_target = st.radio("当前角色", ["中小学教师", "教学管理者", "学生"], horizontal=True)
        
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        # --- 分区管理 ---
        st.markdown("### 一、 分区与指导语管理")
        c.execute("SELECT id, section_name, intro_text FROM sections WHERE role=?", (role_target,))
        for sec in c.fetchall():
            col1, col2, col3, col4 = st.columns([2, 4, 1, 1])
            col1.write(f"**{sec[1]}**")
            col2.write(sec[2] if sec[2] else "无提示语")
            if col3.button("编辑", key=f"edit_sec_{sec[0]}"):
                st.session_state.edit_sec = (sec[0], sec[1], sec[2])
                st.rerun()
            if col4.button("删除", key=f"del_sec_{sec[0]}"):
                c.execute("DELETE FROM sections WHERE id=?", (sec[0],))
                conn.commit(); st.rerun()

        if st.session_state.edit_sec:
            s_id, s_name_old, s_intro_old = st.session_state.edit_sec
            with st.form("edit_sec_form"):
                st.write("编辑分区")
                new_s_name = st.text_input("分区名称", value=s_name_old)
                new_s_intro = st.text_input("提示语", value=s_intro_old)
                if st.form_submit_button("保存修改"):
                    c.execute("UPDATE sections SET section_name=?, intro_text=? WHERE id=?", (new_s_name, new_s_intro, s_id))
                    conn.commit()
                    st.session_state.edit_sec = None
                    st.rerun()

        with st.form("add_sec"):
            c1, c2 = st.columns(2)
            s_name = c1.text_input("新建分区名称")
            s_intro = c2.text_input("该分区提示语")
            if st.form_submit_button("新增分区"):
                if s_name:
                    c.execute("INSERT INTO sections (role, section_name, intro_text) VALUES (?, ?, ?)", (role_target, s_name, s_intro))
                    conn.commit(); st.success("成功"); st.rerun()
                    
        st.divider()
        
        # --- 题目管理 ---
        st.markdown("### 二、 题目管理")
        c.execute("SELECT id, section_name, title, q_type, options, status FROM questions WHERE role=?", (role_target,))
        for q in c.fetchall():
            col1, col2, col3, col4, col5, col6 = st.columns([1, 2, 1, 1, 1, 1])
            col1.write(q[1])
            col2.write(q[2])
            col3.write(q[3])
            col4.write("启用" if q[5] == 'active' else "停用")
            
            if col5.button("编辑", key=f"edit_q_{q[0]}"):
                st.session_state.edit_q = (q[0], q[1], q[2], q[3], q[4])
                st.rerun()
                
            # 停用/启用 切换
            btn_label = "停用" if q[5] == 'active' else "启用"
            if col6.button(btn_label, key=f"toggle_q_{q[0]}"):
                new_status = 'inactive' if q[5] == 'active' else 'active'
                c.execute("UPDATE questions SET status=? WHERE id=?", (new_status, q[0]))
                conn.commit(); st.rerun()
                
            # 删除按钮
            if st.button("删除该题", key=f"del_q_{q[0]}"):
                # 检查是否有作答记录
                c.execute("SELECT COUNT(*) FROM answers WHERE q_id=?", (q[0],))
                if c.fetchone()[0] > 0:
                    st.error("该题已有作答记录，无法物理删除，请使用【停用】。")
                else:
                    c.execute("DELETE FROM questions WHERE id=?", (q[0],))
                    conn.commit(); st.rerun()

        if st.session_state.edit_q:
            q_id, q_sec_old, q_title_old, q_type_old, q_opts_old = st.session_state.edit_q
            with st.form("edit_q_form"):
                st.write("编辑题目")
                new_q_sec = st.text_input("所属分区", value=q_sec_old)
                new_q_title = st.text_input("题干", value=q_title_old)
                new_q_type = st.text_input("题型", value=q_type_old)
                new_q_opts = st.text_area("选项 (每行一个，量表题可不填)", value=q_opts_old)
                if st.form_submit_button("保存修改"):
                    c.execute("UPDATE questions SET section_name=?, title=?, q_type=?, options=? WHERE id=?", 
                              (new_q_sec, new_q_title, new_q_type, new_q_opts, q_id))
                    conn.commit()
                    st.session_state.edit_q = None
                    st.rerun()

        with st.form("add_q"):
            st.write("新增题目")
            c1, c2 = st.columns(2)
            new_sec = c1.text_input("所属分区名称")
            new_type = c2.selectbox("题型", ["单选题", "多选题", "量表题(1-5)", "填空题"])
            new_title = st.text_input("题干")
            new_opts = st.text_area("选项 (每行一个，量表题不需要填)")
            is_required = st.checkbox("是否必答", value=True)
            if st.form_submit_button("新增题目"):
                if new_title:
                    c.execute("INSERT INTO questions (role, section_name, title, q_type, options, is_required) VALUES (?, ?, ?, ?, ?, ?)", 
                              (role_target, new_sec, new_title, new_type, new_opts, int(is_required)))
                    conn.commit(); st.success("成功"); st.rerun()
        conn.close()
        st.markdown("</div>", unsafe_allow_html=True)

    # ============ 5. 账号管理 ============
    with tab5:
        st.markdown("<div class='big-card'><h4>账号管理</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        c.execute("SELECT username, role, school FROM users WHERE role != '系统管理员'")
        for u in c.fetchall():
            col1, col2, col3, col4, col5 = st.columns([2, 2, 2, 1, 1])
            col1.write(u[0])
            col2.write(u[1])
            col3.write(u[2])
            if col4.button("编辑", key=f"edit_u_{u[0]}"):
                st.session_state.edit_u = u[0]
                st.rerun()
            if col5.button("删除", key=f"del_u_{u[0]}"):
                c.execute("DELETE FROM answers WHERE username=?", (u[0],))
                c.execute("DELETE FROM users WHERE username=?", (u[0],))
                conn.commit(); st.rerun()

        if st.session_state.edit_u:
            c.execute("SELECT password, role, school FROM users WHERE username=?", (st.session_state.edit_u,))
            edit_u_data = c.fetchone()
            with st.form("edit_u_form"):
                st.write(f"编辑账号：{st.session_state.edit_u}")
                e_u_pwd = st.text_input("密码", value=edit_u_data[0])
                e_u_role = st.text_input("身份", value=edit_u_data[1])
                e_u_school = st.text_input("学校", value=edit_u_data[2])
                if st.form_submit_button("保存修改"):
                    c.execute("UPDATE users SET password=?, role=?, school=? WHERE username=?", 
                              (e_u_pwd, e_u_role, e_u_school, st.session_state.edit_u))
                    conn.commit()
                    st.session_state.edit_u = None
                    st.rerun()

        with st.form("add_user"):
            st.write("新增账号")
            c1, c2 = st.columns(2)
            u_name = c1.text_input("账号")
            u_pwd = c2.text_input("密码", value="223322")
            u_role = st.selectbox("身份", ["中小学教师", "教学管理者", "学生", "负责人"])
            u_school = st.text_input("学校")
            if st.form_submit_button("新增"):
                if u_name:
                    try:
                        c.execute("INSERT INTO users VALUES (?, ?, ?, ?)", (u_name, u_pwd, u_role, u_school))
                        conn.commit(); st.success("成功")
                    except: st.error("账号已存在")
                    st.rerun()
        conn.close()
        st.markdown("</div>", unsafe_allow_html=True)

    # ============ 6. 门户与链接 ============
    with tab6:
        st.markdown("<div class='big-card'><h4>门户与链接配置</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        st.markdown("#### 已保存的链接")
        c.execute("SELECT role, title, link FROM external_links")
        for link_row in c.fetchall():
            col1, col2, col3, col4, col5 = st.columns([2, 2, 4, 1, 1])
            col1.write(link_row[0])
            col2.write(link_row[1])
            col3.write(link_row[2])
            if col4.button("编辑", key=f"edit_link_{link_row[0]}"):
                st.session_state.edit_link = link_row[0]
                st.rerun()
            if col5.button("删除", key=f"del_link_{link_row[0]}"):
                c.execute("DELETE FROM external_links WHERE role=?", (link_row[0],))
                conn.commit(); st.rerun()

        if st.session_state.edit_link:
            c.execute("SELECT link, title, note FROM external_links WHERE role=?", (st.session_state.edit_link,))
            edit_link_data = c.fetchone()
            with st.form("edit_link_form"):
                st.write(f"编辑链接：{st.session_state.edit_link}")
                e_link = st.text_input("链接 URL", value=edit_link_data[0])
                e_title = st.text_input("显示名称", value=edit_link_data[1])
                e_note = st.text_area("备注", value=edit_link_data[2])
                if st.form_submit_button("保存修改"):
                    c.execute("UPDATE external_links SET link=?, title=?, note=? WHERE role=?", (e_link, e_title, e_note, st.session_state.edit_link))
                    conn.commit()
                    st.session_state.edit_link = None
                    st.rerun()

        st.divider()
        st.markdown("#### 新增链接")
        with st.form("add_link_form"):
            role_link = st.selectbox("配置角色", ["中小学教师", "教学管理者", "学生", "负责人"])
            new_link = st.text_input("问卷星/小程序链接 (URL)")
            new_title = st.text_input("显示名称")
            new_note = st.text_area("备注")
            
            if st.form_submit_button("保存配置"):
                c.execute("INSERT OR REPLACE INTO external_links (role, link, title, note) VALUES (?, ?, ?, ?)", (role_link, new_link, new_title, new_note))
                conn.commit(); st.success("已保存！"); st.rerun()
        conn.close()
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
        c.execute("SELECT link, title FROM external_links WHERE role=?", (st.session_state.role,))
        ext_res = c.fetchone()
        ext_link = ext_res[0] if ext_res else ""
        ext_title = ext_res[1] if ext_res and ext_res[1] else "填写正式问卷"
        conn.close()

        c1, c2 = st.columns(2)
        if st.session_state.role == "负责人":
            if c1.button("提交佐证材料", use_container_width=True): st.session_state.page = "upload"; st.rerun()
        else:
            if ext_link and ext_link.startswith("http"):
                st.markdown(f'<a href="{ext_link}" target="_blank"><button style="width:100%; height:50px; background-color:#2563EB; color:white; border:none; border-radius:8px; font-size:16px; margin-bottom:20px;">{ext_title}</button></a>', unsafe_allow_html=True)
            else:
                if c1.button(ext_title, use_container_width=True): st.session_state.page = "survey"; st.rerun()
            if c2.button("我的答卷与结果", use_container_width=True): st.session_state.page = "result"; st.rerun()
        
        st.markdown("</div>", unsafe_allow_html=True)

    elif st.session_state.page == "survey":
        conn = sqlite3.connect("eval_system.db")
        # 只查询 status='active' 的题目
        qs = pd.read_sql_query("SELECT id, section_name, title, q_type, options FROM questions WHERE role=? AND status='active' ORDER BY id", conn, params=(st.session_state.role,))
        c = conn.cursor()
        c.execute("SELECT section_name, intro_text FROM sections WHERE role=?", (st.session_state.role,))
        sec_dict = dict(c.fetchall())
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
                    st.success("提交成功")
                    st.session_state.page = "home"
                    st.rerun()

    elif st.session_state.page == "upload":
        st.markdown("<div class='big-card'><h4>佐证材料提交</h4>", unsafe_allow_html=True)
        st.text_input("学校名称", value=st.session_state.school, disabled=True)
        st.text_input("地区", placeholder="例如：陕西省西安市")
        st.text_input("联系人", value=st.session_state.user)
        st.text_area("说明")
        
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
                        c.execute("INSERT INTO files (username, school, region, contact, file_category, filename, time) VALUES (?, ?, ?, ?, ?, ?, ?)", 
                                  (st.session_state.user, st.session_state.school, "", st.session_state.user, cat, file.name, now))
                        count += 1
                conn.commit(); conn.close()
                if count > 0: st.success(f"成功提交 {count} 份材料")
                else: st.warning("没有选择文件")
        st.markdown("</div>", unsafe_allow_html=True)

    elif st.session_state.page == "result":
        st.markdown("<div class='big-card'><h4>我的答卷与结果</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_my = pd.read_sql_query("SELECT q.title as 题目, a.answer as 回答, a.time as 时间 FROM answers a JOIN questions q ON a.q_id=q.id WHERE a.username=?", conn, params=(st.session_state.user,))
        conn.close()
        
        if not df_my.empty:
            st.dataframe(df_my, use_container_width=True)
            if st.button("生成AI评估"):
                with st.spinner("分析中..."):
                    text = "\n".join([f"{r['题目']}: {r['回答']}" for _, r in df_my.iterrows()])
                    try:
                        client = OpenAI(api_key=ZHIPU_API_KEY, base_url="https://open.bigmodel.cn/api/paas/v4/")
                        res = client.chat.completions.create(model="glm-4-flash", messages=[{"role": "user", "content": f"根据作答，给出200字诊断：\n{text}"}])
                        st.info(res.choices[0].message.content)
                    except: st.error("AI调用失败")
        else:
            st.info("您还没有填写过问卷。")
            
        if st.button("返回首页"): st.session_state.page="home"; st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)        c = conn.cursor()
        c.execute("SELECT link, title FROM external_links WHERE role=?", (st.session_state.role,))
        ext_res = c.fetchone()
        ext_link = ext_res[0] if ext_res else ""
        ext_title = ext_res[1] if ext_res and ext_res[1] else "填写正式问卷"
        conn.close()

        c1, c2 = st.columns(2)
        if st.session_state.role == "负责人":
            if c1.button("提交佐证材料", use_container_width=True): st.session_state.page = "upload"; st.rerun()
        else:
            if ext_link and ext_link.startswith("http"):
                st.markdown(f'<a href="{ext_link}" target="_blank"><button style="width:100%; height:50px; background-color:#2563EB; color:white; border:none; border-radius:8px; font-size:16px; margin-bottom:20px;">{ext_title}</button></a>', unsafe_allow_html=True)
            else:
                if c1.button(ext_title, use_container_width=True): st.session_state.page = "survey"; st.rerun()
            if c2.button("我的答卷与结果", use_container_width=True): st.session_state.page = "result"; st.rerun()
        
        st.markdown("</div>", unsafe_allow_html=True)

    elif st.session_state.page == "survey":
        conn = sqlite3.connect("eval_system.db")
        qs = pd.read_sql_query("SELECT id, section_name, title, q_type, options FROM questions WHERE role=? ORDER BY id", conn, params=(st.session_state.role,))
        c = conn.cursor()
        c.execute("SELECT section_name, intro_text FROM sections WHERE role=?", (st.session_state.role,))
        sec_dict = dict(c.fetchall())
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
                    st.success("提交成功")
                    st.session_state.page = "home"
                    st.rerun()

    elif st.session_state.page == "upload":
        st.markdown("<div class='big-card'><h4>佐证材料提交</h4>", unsafe_allow_html=True)
        st.text_input("学校名称", value=st.session_state.school, disabled=True)
        st.text_input("地区", placeholder="例如：陕西省西安市")
        st.text_input("联系人", value=st.session_state.user)
        st.text_area("说明")
        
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
                        c.execute("INSERT INTO files (username, school, region, contact, file_category, filename, time) VALUES (?, ?, ?, ?, ?, ?, ?)", 
                                  (st.session_state.user, st.session_state.school, "", st.session_state.user, cat, file.name, now))
                        count += 1
                conn.commit(); conn.close()
                if count > 0: st.success(f"成功提交 {count} 份材料")
                else: st.warning("没有选择文件")
        st.markdown("</div>", unsafe_allow_html=True)

    elif st.session_state.page == "result":
        st.markdown("<div class='big-card'><h4>我的答卷与结果</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_my = pd.read_sql_query("SELECT q.title as 题目, a.answer as 回答, a.time as 时间 FROM answers a JOIN questions q ON a.q_id=q.id WHERE a.username=?", conn, params=(st.session_state.user,))
        conn.close()
        
        if not df_my.empty:
            st.dataframe(df_my, use_container_width=True)
            if st.button("生成AI评估"):
                with st.spinner("分析中..."):
                    text = "\n".join([f"{r['题目']}: {r['回答']}" for _, r in df_my.iterrows()])
                    try:
                        client = OpenAI(api_key=ZHIPU_API_KEY, base_url="https://open.bigmodel.cn/api/paas/v4/")
                        res = client.chat.completions.create(model="glm-4-flash", messages=[{"role": "user", "content": f"根据作答，给出200字诊断：\n{text}"}])
                        st.info(res.choices[0].message.content)
                    except: st.error("AI调用失败")
        else:
            st.info("您还没有填写过问卷。")
            
        if st.button("返回首页"): st.session_state.page="home"; st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)                    if row['q_type'] == '量表题(1-5)':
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
                    st.success("提交成功")
                    st.session_state.page = "home"
                    st.rerun()

    elif st.session_state.page == "upload":
        st.markdown("<div class='big-card'><h4>佐证材料提交</h4>", unsafe_allow_html=True)
        st.text_input("学校名称", value=st.session_state.school, disabled=True)
        st.text_input("地区", placeholder="例如：陕西省西安市")
        st.text_input("联系人", value=st.session_state.user)
        st.text_area("说明")
        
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
                        c.execute("INSERT INTO files (username, school, region, contact, file_category, filename, time) VALUES (?, ?, ?, ?, ?, ?, ?)", 
                                  (st.session_state.user, st.session_state.school, "", st.session_state.user, cat, file.name, now))
                        count += 1
                conn.commit(); conn.close()
                if count > 0: st.success(f"成功提交 {count} 份材料")
                else: st.warning("没有选择文件")
        st.markdown("</div>", unsafe_allow_html=True)

    elif st.session_state.page == "result":
        st.markdown("<div class='big-card'><h4>我的答卷与结果</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_my = pd.read_sql_query("SELECT q.title as 题目, a.answer as 回答, a.time as 时间 FROM answers a JOIN questions q ON a.q_id=q.id WHERE a.username=?", conn, params=(st.session_state.user,))
        conn.close()
        
        if not df_my.empty:
            st.dataframe(df_my, use_container_width=True)
            if st.button("生成AI评估"):
                with st.spinner("分析中..."):
                    text = "\n".join([f"{r['题目']}: {r['回答']}" for _, r in df_my.iterrows()])
                    try:
                        client = OpenAI(api_key=ZHIPU_API_KEY, base_url="https://open.bigmodel.cn/api/paas/v4/")
                        res = client.chat.completions.create(model="glm-4-flash", messages=[{"role": "user", "content": f"根据作答，给出200字诊断：\n{text}"}])
                        st.info(res.choices[0].message.content)
                    except: st.error("AI调用失败")
        else:
            st.info("您还没有填写过问卷。")
            
        if st.button("返回首页"): st.session_state.page="home"; st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
