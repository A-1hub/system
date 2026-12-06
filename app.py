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

# 状态管理
if "login" not in st.session_state: 
    st.session_state.login = False
if "edit_sec" not in st.session_state: 
    st.session_state.edit_sec = None
if "edit_q" not in st.session_state: 
    st.session_state.edit_q = None
if "edit_u" not in st.session_state: 
    st.session_state.edit_u = None
if "edit_link" not in st.session_state: 
    st.session_state.edit_link = None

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
                c.execute("SELECT role, school FROM users WHERE username=? AND password=?", (u, p))
                res = c.fetchone()
                conn.close()
                if res:
                    st.session_state.login = True
                    st.session_state.role = res[0]
                    st.session_state.user = u
                    st.session_state.school = res[1]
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

    # 总览看板（卡片化）
    with tab1:
        st.subheader("数据总览")
        conn = sqlite3.connect("eval_system.db")
        df_ans = pd.read_sql_query("SELECT * FROM answers", conn)
        df_files = pd.read_sql_query("SELECT COUNT(*) as cnt FROM files", conn)
        conn.close()
        
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            with st.container(border=True):
                st.metric("答卷总数", len(df_ans))
        with c2:
            with st.container(border=True):
                st.metric("覆盖学校数", df_ans['school'].nunique() if not df_ans.empty else 0)
        with c3:
            with st.container(border=True):
                st.metric("材料文件数", df_files['cnt'].iloc[0] if not df_files.empty else 0)
        with c4:
            with st.container(border=True):
                st.metric("待生成AI分析", 0)

        st.divider()
        st.subheader("分身份统计")
        with st.container(border=True):
            stat_data = pd.DataFrame({
                "身份": ["中小学教师", "教学管理者", "学生"],
                "样本数": [len(df_ans[df_ans['role'] == '中小学教师']), len(df_ans[df_ans['role'] == '教学管理者']), len(df_ans[df_ans['role'] == '学生'])],
                "说明": ["问卷1（教师版）", "问卷2（管理者版）", "问卷3（学生版）"]
            })
            st.dataframe(stat_data, use_container_width=True, hide_index=True)

        st.divider()
        st.subheader("成熟度等级分布")
        with st.container(border=True):
            col_a, col_b = st.columns([2, 8])
            col_a.success("L5 引领期")
            col_b.progress(100)
            col_a, col_b = st.columns([2, 8])
            col_a.info("L4 融合期")
            col_b.progress(0)
            col_a, col_b = st.columns([2, 8])
            col_a.warning("L3 规范期")
            col_b.progress(0)

    # 答卷明细
    with tab2:
        st.subheader("答卷明细")
        conn = sqlite3.connect("eval_system.db")
        df = pd.read_sql_query("SELECT a.school as 学校, a.role as 身份, q.title as 题目, a.answer as 回答, a.time as 提交时间 FROM answers a JOIN questions q ON a.q_id=q.id", conn)
        conn.close()
        if not df.empty:
            st.dataframe(df, use_container_width=True)
            csv = df.to_csv(index=False).encode('utf-8-sig')
            st.download_button("导出当前结果 Excel", csv, "答卷明细.csv", "text/csv")
        else:
            st.info("暂无数据")

    # 佐证材料
    with tab3:
        st.subheader("佐证材料提交记录")
        conn = sqlite3.connect("eval_system.db")
        df_f = pd.read_sql_query("SELECT username as 联系人, school as 学校, file_category as 分类, filename as 文件名, time as 提交时间 FROM files", conn)
        conn.close()
        if not df_f.empty:
            st.dataframe(df_f, use_container_width=True)
        else:
            st.info("暂无材料提交")

    # 题库管理（已修复编辑按钮逻辑）
    with tab4:
        st.subheader("题库管理")
        role_target = st.radio("当前角色", ["中小学教师", "教学管理者", "学生"], horizontal=True)
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        st.write("**一、 分区与指导语**")
        c.execute("SELECT id, section_name, intro_text FROM sections WHERE role=?", (role_target,))
        for sec in c.fetchall():
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([2, 4, 1, 1])
                col1.write(f"**{sec[1]}**")
                col2.write(sec[2] if sec[2] else "无提示语")
                if col3.button("编辑", key=f"edit_sec_{sec[0]}"):
                    st.session_state.edit_sec = (sec[0], sec[1], sec[2])
                    st.rerun()
                if col4.button("删除", key=f"del_sec_{sec[0]}"):
                    c.execute("DELETE FROM sections WHERE id=?", (sec[0],))
                    conn.commit()
                    st.rerun()

        if st.session_state.edit_sec:
            s_id, s_name, s_intro = st.session_state.edit_sec
            with st.form("edit_sec_form"):
                st.write("修改分区")
                ns = st.text_input("分区名称", value=s_name)
                ni = st.text_input("提示语", value=s_intro)
                if st.form_submit_button("保存"):
                    c.execute("UPDATE sections SET section_name=?, intro_text=? WHERE id=?", (ns, ni, s_id))
                    conn.commit()
                    st.session_state.edit_sec = None
                    st.rerun()

        with st.form("add_sec"):
            c1, c2 = st.columns(2)
            ns = c1.text_input("新建分区名称")
            ni = c2.text_input("提示语")
            if st.form_submit_button("添加分区"):
                if ns:
                    c.execute("INSERT INTO sections (role, section_name, intro_text) VALUES (?, ?, ?)", (role_target, ns, ni))
                    conn.commit()
                    st.rerun()

        st.divider()
        st.write("**二、 题目管理**")
        c.execute("SELECT id, section_name, title, q_type, options, status FROM questions WHERE role=?", (role_target,))
        for q in c.fetchall():
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([1, 4, 1, 1])
                col1.write(f"**{q[1]}**")
                col2.write(q[2])
                if col3.button("编辑", key=f"edit_q_{q[0]}"):
                    st.session_state.edit_q = q
                    st.rerun()
                if col4.button("删除", key=f"del_q_{q[0]}"):
                    c.execute("DELETE FROM questions WHERE id=?", (q[0],))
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
                    c.execute("UPDATE questions SET section_name=?, title=?, q_type=?, options=? WHERE id=?", (eq_sec, eq_title, eq_type, eq_opts, q_id))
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
                        c.execute("INSERT INTO questions (role, section_name, title, q_type, options) VALUES (?, ?, ?, ?, ?)", (role_target, q_sec, q_title, q_type, q_opts))
                        conn.commit()
                        st.rerun()
        conn.close()

    # 账号管理
    with tab5:
        st.subheader("账号管理")
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        c.execute("SELECT username, role, school FROM users")
        users = c.fetchall()
        for u in users:
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([2, 3, 1, 1])
                col1.write(f"**{u[0]}**")
                col2.write(f"{u[1]} - {u[2]}")
                if col3.button("编辑", key=f"edit_u_{u[0]}"):
                    st.session_state.edit_u = u
                    st.rerun()
                if col4.button("删除", key=f"del_u_{u[0]}"):
                    c.execute("DELETE FROM users WHERE username=?", (u[0],))
                    conn.commit()
                    st.rerun()
                    
        if st.session_state.edit_u:
            u_name, u_role, u_school = st.session_state.edit_u
            with st.form("edit_u_form"):
                st.write(f"修改账号: {u_name}")
                nu_role = st.selectbox("身份", ["系统管理员", "中小学教师", "教学管理者", "学生", "负责人"], index=["系统管理员", "中小学教师", "教学管理者", "学生", "负责人"].index(u_role) if u_role in ["系统管理员", "中小学教师", "教学管理者", "学生", "负责人"] else 0)
                nu_school = st.text_input("所属学校", value=u_school)
                nu_pwd = st.text_input("重置密码 (留空不修改)")
                if st.form_submit_button("保存"):
                    if nu_pwd:
                        c.execute("UPDATE users SET role=?, school=?, password=? WHERE username=?", (nu_role, nu_school, nu_pwd, u_name))
                    else:
                        c.execute("UPDATE users SET role=?, school=? WHERE username=?", (nu_role, nu_school, u_name))
                    conn.commit()
                    st.session_state.edit_u = None
                    st.rerun()

        with st.form("add_u_form"):
            st.write("添加账号")
            au_name = st.text_input("账号名")
            au_pwd = st.text_input("密码")
            au_role = st.selectbox("身份", ["中小学教师", "教学管理者", "学生", "负责人", "系统管理员"])
            au_school = st.text_input("学校")
            if st.form_submit_button("创建账号"):
                if au_name and au_pwd:
                    try:
                        c.execute("INSERT INTO users VALUES (?, ?, ?, ?)", (au_name, au_pwd, au_role, au_school))
                        conn.commit()
                        st.success("添加成功")
                        st.rerun()
                    except:
                        st.error("账号已存在")
        conn.close()

    # 门户与链接 (问卷星)
    with tab6:
        st.subheader("门户与链接管理")
        st.info("用于控制教师、管理者、学生登录后，是否直接内部跳转到问卷星。")
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        c.execute("SELECT role, title, link, is_active FROM external_links")
        links = c.fetchall()
        for l in links:
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([2, 4, 1, 1])
                status = "已启用" if l[3] == 1 else "已禁用"
                col1.write(f"**{l[0]}** ({status})")
                col2.write(f"{l[1]}: {l[2]}")
                if col3.button("编辑", key=f"edit_l_{l[0]}"):
                    st.session_state.edit_link = l
                    st.rerun()
                if col4.button("删除", key=f"del_l_{l[0]}"):
                    c.execute("DELETE FROM external_links WHERE role=?", (l[0],))
                    conn.commit()
                    st.rerun()

        if st.session_state.edit_link:
            e_role, e_title, e_link, e_active = st.session_state.edit_link
            with st.form("edit_l_form"):
                st.write(f"修改链接: {e_role}")
                ne_title = st.text_input("链接标题", value=e_title)
                ne_link = st.text_input("链接地址", value=e_link)
                ne_active = st.checkbox("是否启用", value=(e_active==1))
                if st.form_submit_button("保存"):
                    c.execute("UPDATE external_links SET title=?, link=?, is_active=? WHERE role=?", (ne_title, ne_link, 1 if ne_active else 0, e_role))
                    conn.commit()
                    st.session_state.edit_link = None
                    st.rerun()

        with st.form("add_l_form"):
            st.write("添加/覆盖链接")
            al_role = st.selectbox("目标角色", ["中小学教师", "教学管理者", "学生"])
            al_title = st.text_input("链接标题 (如：请前往问卷星填写)")
            al_link = st.text_input("问卷星链接")
            al_active = st.checkbox("立即启用", value=True)
            if st.form_submit_button("保存"):
                if al_link:
                    c.execute("INSERT OR REPLACE INTO external_links (role, title, link, is_active) VALUES (?, ?, ?, ?)", (al_role, al_title, al_link, 1 if al_active else 0))
                    conn.commit()
                    st.rerun()
        conn.close()

# ================= 答题端 =================
elif st.session_state.role in ["中小学教师", "教学管理者", "学生"]:
    st.sidebar.success(f"当前身份：{st.session_state.role}")
    if st.sidebar.button("退出登录"):
        st.session_state.clear()
        st.rerun()

    st.title("评估问卷填报")
    
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute("SELECT title, link FROM external_links WHERE role=? AND is_active=1", (st.session_state.role,))
    ext_link = c.fetchone()
    
    if ext_link:
        st.info("提示：请点击下方链接完成问卷填写。")
        st.link_button(ext_link[0], ext_link[1], type="primary", use_container_width=True)
        st.divider()
        st.write("或者您可以直接在下方系统内填写：")

    c.execute("SELECT section_name, intro_text FROM sections WHERE role=?", (st.session_state.role,))
    sections = c.fetchall()
    
    with st.form("answer_form"):
        answers_to_save = []
        for sec_name, intro in sections:
            st.header(sec_name)
            if intro:
                st.write(intro)
            
            c.execute("SELECT id, title, q_type, options FROM questions WHERE role=? AND section_name=? AND status='active'", (st.session_state.role, sec_name))
            questions = c.fetchall()
            
            for q_id, q_title, q_type, q_opts in questions:
                st.write(f"**{q_title}**")
                
                # 量度题选项带文字
                if q_type == "量表题 (1-5)":
                    scale_labels = {
                        "1": "1-非常不符合", 
                        "2": "2-比较不符合", 
                        "3": "3-一般", 
                        "4": "4-比较符合", 
                        "5": "5-非常符合"
                    }
                    val = st.radio(
                        label=q_title, 
                        options=["1", "2", "3", "4", "5"], 
                        format_func=lambda x: scale_labels.get(x, x), 
                        horizontal=True, 
                        key=f"q_{q_id}",
                        label_visibility="collapsed"
                    )
                    answers_to_save.append((q_id, val))
                    
                elif q_type == "单选题":
                    opts = [o.strip() for o in q_opts.split("\n") if o.strip()]
                    val = st.radio(label=q_title, options=opts, key=f"q_{q_id}", label_visibility="collapsed")
                    answers_to_save.append((q_id, val))
                    
                elif q_type == "多选题":
                    opts = [o.strip() for o in q_opts.split("\n") if o.strip()]
                    val = st.multiselect(label=q_title, options=opts, key=f"q_{q_id}", label_visibility="collapsed")
                    answers_to_save.append((q_id, ",".join(val)))
                    
                st.write("---")
                
        if st.form_submit_button("提交问卷", type="primary"):
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for q_id, ans in answers_to_save:
                c.execute("INSERT INTO answers (username, school, role, q_id, answer, time) VALUES (?, ?, ?, ?, ?, ?)", 
                          (st.session_state.user, st.session_state.school, st.session_state.role, q_id, str(ans), now))
            conn.commit()
            st.success("问卷提交成功！")
    conn.close()

# ================= 负责人材料端 =================
elif st.session_state.role == "负责人":
    st.sidebar.success(f"当前身份：负责人 ({st.session_state.school})")
    if st.sidebar.button("退出登录"):
        st.session_state.clear()
        st.rerun()

    st.title("佐证材料提交")
    
    # 上一版完整的提交表单
    with st.form("upload_file"):
        col1, col2 = st.columns(2)
        contact = col1.text_input("联系人")
        region = col2.text_input("地区")
        
        file_cat = st.text_input("文件分类 (如：发展规划、实施方案)")
        uploaded_file = st.file_uploader("选择文件")
        
        if st.form_submit_button("上传材料", type="primary"):
            if uploaded_file and file_cat:
                if not os.path.exists("uploads"): 
                    os.makedirs("uploads")
                filepath = os.path.join("uploads", uploaded_file.name)
                with open(filepath, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                c.execute("INSERT INTO files (username, school, region, contact, file_category, filename, time) VALUES (?, ?, ?, ?, ?, ?, ?)",
                          (st.session_state.user, st.session_state.school, region, contact, file_cat, uploaded_file.name, now))
                conn.commit()
                conn.close()
                st.success("上传成功！")
                st.rerun()
            else:
                st.error("请填写完整信息并选择文件。")

    st.divider()
    
    # 已提交列表 + 唯一的撤回按钮
    st.subheader("已提交材料清单")
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute("SELECT id, file_category, filename, time FROM files WHERE school=?", (st.session_state.school,))
    uploaded_files = c.fetchall()
    
    if uploaded_files:
        for f_id, f_cat, f_name, f_time in uploaded_files:
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([2, 4, 3, 2])
                col1.write(f"**{f_cat}**")
                col2.write(f"{f_name}")
                col3.caption(f"时间: {f_time}")
                
                # 就是这行按钮，别的一概没动
                if col4.button("撤回重传", key=f"del_file_{f_id}"):
                    c.execute("DELETE FROM files WHERE id=?", (f_id,))
                    conn.commit()
                    
                    filepath = os.path.join("uploads", f_name)
                    if os.path.exists(filepath):
                        os.remove(filepath)
                        
                    st.success("已撤回，请重新上传。")
                    st.rerun()
    else:
        st.info("暂无提交记录。")
    conn.close()                    c.execute("UPDATE sections SET section_name=?, intro_text=? WHERE id=?", (ns, ni, s_id))
                    conn.commit()
                    st.session_state.edit_sec = None
                    st.rerun()

        with st.form("add_sec"):
            c1, c2 = st.columns(2)
            ns = c1.text_input("新建分区名称")
            ni = c2.text_input("提示语")
            if st.form_submit_button("添加分区"):
                if ns:
                    c.execute("INSERT INTO sections (role, section_name, intro_text) VALUES (?, ?, ?)", (role_target, ns, ni))
                    conn.commit()
                    st.rerun()

        st.divider()
        st.write("**二、 题目管理**")
        c.execute("SELECT id, section_name, title, q_type, options, status FROM questions WHERE role=?", (role_target,))
        for q in c.fetchall():
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([1, 4, 1, 1])
                col1.write(f"**{q[1]}**")
                col2.write(q[2])
                if col3.button("编辑", key=f"edit_q_{q[0]}"):
                    st.session_state.edit_q = q
                    st.rerun()
                if col4.button("删除", key=f"del_q_{q[0]}"):
                    c.execute("DELETE FROM questions WHERE id=?", (q[0],))
                    conn.commit()
                    st.rerun()
                    
        # 修复的编辑表单逻辑
        if st.session_state.edit_q:
            q_id, q_sec, q_title, q_type, q_opts, q_status = st.session_state.edit_q
            with st.form("edit_q_form"):
                st.write(f"修改题目 (ID: {q_id})")
                eq_sec = st.text_input("所属分区", value=q_sec)
                eq_title = st.text_input("题干", value=q_title)
                eq_type = st.selectbox("题型", ["单选题", "多选题", "量表题 (1-5)"], index=["单选题", "多选题", "量表题 (1-5)"].index(q_type) if q_type in ["单选题", "多选题", "量表题 (1-5)"] else 0)
                eq_opts = st.text_area("选项", value=q_opts if q_opts else "")
                if st.form_submit_button("保存修改"):
                    c.execute("UPDATE questions SET section_name=?, title=?, q_type=?, options=? WHERE id=?", (eq_sec, eq_title, eq_type, eq_opts, q_id))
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
                        c.execute("INSERT INTO questions (role, section_name, title, q_type, options) VALUES (?, ?, ?, ?, ?)", (role_target, q_sec, q_title, q_type, q_opts))
                        conn.commit()
                        st.rerun()
        conn.close()

    # 账号管理 (补全真实增删改查功能)
    with tab5:
        st.subheader("账号管理")
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        c.execute("SELECT username, role, school FROM users")
        users = c.fetchall()
        for u in users:
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([2, 3, 1, 1])
                col1.write(f"**{u[0]}**")
                col2.write(f"{u[1]} - {u[2]}")
                if col3.button("编辑", key=f"edit_u_{u[0]}"):
                    st.session_state.edit_u = u
                    st.rerun()
                if col4.button("删除", key=f"del_u_{u[0]}"):
                    c.execute("DELETE FROM users WHERE username=?", (u[0],))
                    conn.commit()
                    st.rerun()
                    
        if st.session_state.edit_u:
            u_name, u_role, u_school = st.session_state.edit_u
            with st.form("edit_u_form"):
                st.write(f"修改账号: {u_name}")
                nu_role = st.selectbox("身份", ["系统管理员", "中小学教师", "教学管理者", "学生", "负责人"], index=["系统管理员", "中小学教师", "教学管理者", "学生", "负责人"].index(u_role) if u_role in ["系统管理员", "中小学教师", "教学管理者", "学生", "负责人"] else 0)
                nu_school = st.text_input("所属学校", value=u_school)
                nu_pwd = st.text_input("重置密码 (留空不修改)")
                if st.form_submit_button("保存"):
                    if nu_pwd:
                        c.execute("UPDATE users SET role=?, school=?, password=? WHERE username=?", (nu_role, nu_school, nu_pwd, u_name))
                    else:
                        c.execute("UPDATE users SET role=?, school=? WHERE username=?", (nu_role, nu_school, u_name))
                    conn.commit()
                    st.session_state.edit_u = None
                    st.rerun()

        with st.form("add_u_form"):
            st.write("添加账号")
            au_name = st.text_input("账号名")
            au_pwd = st.text_input("密码")
            au_role = st.selectbox("身份", ["中小学教师", "教学管理者", "学生", "负责人", "系统管理员"])
            au_school = st.text_input("学校")
            if st.form_submit_button("创建账号"):
                if au_name and au_pwd:
                    try:
                        c.execute("INSERT INTO users VALUES (?, ?, ?, ?)", (au_name, au_pwd, au_role, au_school))
                        conn.commit()
                        st.success("添加成功")
                        st.rerun()
                    except:
                        st.error("账号已存在")
        conn.close()

    # 门户与链接 (补全问卷星外部链接跳转功能)
    with tab6:
        st.subheader("门户与链接管理")
        st.info("用于控制教师、管理者、学生登录后，是否直接内部跳转到问卷星。")
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        c.execute("SELECT role, title, link, is_active FROM external_links")
        links = c.fetchall()
        for l in links:
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([2, 4, 1, 1])
                status = "已启用" if l[3] == 1 else "已禁用"
                col1.write(f"**{l[0]}** ({status})")
                col2.write(f"{l[1]}: {l[2]}")
                if col3.button("编辑", key=f"edit_l_{l[0]}"):
                    st.session_state.edit_link = l
                    st.rerun()
                if col4.button("删除", key=f"del_l_{l[0]}"):
                    c.execute("DELETE FROM external_links WHERE role=?", (l[0],))
                    conn.commit()
                    st.rerun()

        if st.session_state.edit_link:
            e_role, e_title, e_link, e_active = st.session_state.edit_link
            with st.form("edit_l_form"):
                st.write(f"修改链接: {e_role}")
                ne_title = st.text_input("链接标题", value=e_title)
                ne_link = st.text_input("链接地址", value=e_link)
                ne_active = st.checkbox("是否启用", value=(e_active==1))
                if st.form_submit_button("保存"):
                    c.execute("UPDATE external_links SET title=?, link=?, is_active=? WHERE role=?", (ne_title, ne_link, 1 if ne_active else 0, e_role))
                    conn.commit()
                    st.session_state.edit_link = None
                    st.rerun()

        with st.form("add_l_form"):
            st.write("添加/覆盖链接")
            al_role = st.selectbox("目标角色", ["中小学教师", "教学管理者", "学生"])
            al_title = st.text_input("链接标题 (如：请前往问卷星填写)")
            al_link = st.text_input("问卷星链接")
            al_active = st.checkbox("立即启用", value=True)
            if st.form_submit_button("保存"):
                if al_link:
                    c.execute("INSERT OR REPLACE INTO external_links (role, title, link, is_active) VALUES (?, ?, ?, ?)", (al_role, al_title, al_link, 1 if al_active else 0))
                    conn.commit()
                    st.rerun()
        conn.close()

# ================= 答题端（包含问卷星联动） =================
elif st.session_state.role in ["中小学教师", "教学管理者", "学生"]:
    st.sidebar.success(f"当前身份：{st.session_state.role}")
    if st.sidebar.button("退出登录"):
        st.session_state.clear()
        st.rerun()

    st.title("评估问卷填报")
    
    # 检查是否有启用的外部问卷星链接
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute("SELECT title, link FROM external_links WHERE role=? AND is_active=1", (st.session_state.role,))
    ext_link = c.fetchone()
    
    if ext_link:
        st.info(f"提示：请点击下方链接完成问卷填写。")
        st.link_button(ext_link[0], ext_link[1], type="primary", use_container_width=True)
        st.divider()
        st.write("或者您可以直接在下方系统内填写：")

    # 内部系统表单
    c.execute("SELECT section_name, intro_text FROM sections WHERE role=?", (st.session_state.role,))
    sections = c.fetchall()
    
    with st.form("answer_form"):
        answers_to_save = []
        for sec_name, intro in sections:
            st.header(sec_name)
            if intro:
                st.write(intro)
            
            c.execute("SELECT id, title, q_type, options FROM questions WHERE role=? AND section_name=? AND status='active'", (st.session_state.role, sec_name))
            questions = c.fetchall()
            
            for q_id, q_title, q_type, q_opts in questions:
                st.write(f"**{q_title}**")
                
                # 【痛点修改2：量度题文字直接展现，防止翻看提示语】
                if q_type == "量表题 (1-5)":
                    scale_labels = {
                        "1": "1-非常不符合", 
                        "2": "2-比较不符合", 
                        "3": "3-一般", 
                        "4": "4-比较符合", 
                        "5": "5-非常符合"
                    }
                    val = st.radio(
                        label=q_title, 
                        options=["1", "2", "3", "4", "5"], 
                        format_func=lambda x: scale_labels.get(x, x), 
                        horizontal=True, 
                        key=f"q_{q_id}",
                        label_visibility="collapsed"
                    )
                    answers_to_save.append((q_id, val))
                    
                elif q_type == "单选题":
                    opts = [o.strip() for o in q_opts.split("\n") if o.strip()]
                    val = st.radio(label=q_title, options=opts, key=f"q_{q_id}", label_visibility="collapsed")
                    answers_to_save.append((q_id, val))
                    
                elif q_type == "多选题":
                    opts = [o.strip() for o in q_opts.split("\n") if o.strip()]
                    val = st.multiselect(label=q_title, options=opts, key=f"q_{q_id}", label_visibility="collapsed")
                    answers_to_save.append((q_id, ",".join(val)))
                    
                st.write("---")
                
        if st.form_submit_button("提交问卷", type="primary"):
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for q_id, ans in answers_to_save:
                c.execute("INSERT INTO answers (username, school, role, q_id, answer, time) VALUES (?, ?, ?, ?, ?, ?)", 
                          (st.session_state.user, st.session_state.school, st.session_state.role, q_id, str(ans), now))
            conn.commit()
            st.success("问卷提交成功！")
    conn.close()

# ================= 负责人材料端 =================
elif st.session_state.role == "负责人":
    st.sidebar.success(f"当前身份：负责人 ({st.session_state.school})")
    if st.sidebar.button("退出登录"):
        st.session_state.clear()
        st.rerun()

    st.title("佐证材料提交")
    
    with st.form("upload_file"):
        file_cat = st.text_input("文件分类 (如：发展规划、实施方案)")
        uploaded_file = st.file_uploader("选择文件")
        if st.form_submit_button("上传材料"):
            if uploaded_file and file_cat:
                if not os.path.exists("uploads"): 
                    os.makedirs("uploads")
                filepath = os.path.join("uploads", uploaded_file.name)
                with open(filepath, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                c.execute("INSERT INTO files (username, school, file_category, filename, time) VALUES (?, ?, ?, ?, ?)",
                          (st.session_state.user, st.session_state.school, file_cat, uploaded_file.name, now))
                conn.commit()
                conn.close()
                st.success("上传成功！")
                st.rerun()
            else:
                st.error("请填写分类并选择文件。")

    st.divider()
    
    # 【痛点修改3：负责人允许撤回重传材料】
    st.subheader("已提交材料清单")
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute("SELECT id, file_category, filename, time FROM files WHERE school=?", (st.session_state.school,))
    uploaded_files = c.fetchall()
    
    if uploaded_files:
        st.info("如果传错文件，可以点击右侧按钮撤回重传。")
        for f_id, f_cat, f_name, f_time in uploaded_files:
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([2, 3, 3, 2])
                col1.write(f"**{f_cat}**")
                col2.write(f"{f_name}")
                col3.caption(f"时间: {f_time}")
                
                if col4.button("撤回重传", key=f"del_file_{f_id}", type="primary"):
                    c.execute("DELETE FROM files WHERE id=?", (f_id,))
                    conn.commit()
                    
                    filepath = os.path.join("uploads", f_name)
                    if os.path.exists(filepath):
                        os.remove(filepath)
                        
                    st.success("已撤回，请重新上传。")
                    st.rerun()
    else:
        st.info("暂无提交记录。")
    conn.close()
