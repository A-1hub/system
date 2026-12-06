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

# ================= 高质感CSS =================
st.markdown("""
<style>
    .custom-card { background-color: #ffffff; border-radius: 12px; padding: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); border: 1px solid #e0e0e0; margin-bottom: 15px; }
    .metric-title { font-size: 14px; color: #666; margin-bottom: 5px; }
    .metric-value { font-size: 32px; font-weight: bold; color: #333; }
    .level-tag { display: inline-block; padding: 5px 15px; border-radius: 20px; color: white; font-weight: bold; font-size: 14px; text-align: center; width: 100px; }
    .L5 { background-color: #008080; }
    .L4 { background-color: #1E90FF; }
    .L3 { background-color: #8A2BE2; }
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
        st.subheader("成熟度等级分布")
        col_a, col_b = st.columns([2, 8])
        col_a.markdown('<div class="level-tag L5">L5 引领期</div>', unsafe_allow_html=True)
        col_b.progress(100)
        col_a, col_b = st.columns([2, 8])
        col_a.markdown('<div class="level-tag L4">L4 融合期</div>', unsafe_allow_html=True)
        col_b.progress(0)
        col_a, col_b = st.columns([2, 8])
        col_a.markdown('<div class="level-tag L3">L3 规范期</div>', unsafe_allow_html=True)
        col_b.progress(0)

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
                sql = "DELETE FROM users WHERE username=?"
                c.execute(sql, (u[0],))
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
                        sql = "UPDATE users SET role=?, school=?, password=? WHERE username=?"
                        c.execute(sql, (nu_role, nu_school, nu_pwd, u_name))
                    else:
                        sql = "UPDATE users SET role=?, school=? WHERE username=?"
                        c.execute(sql, (nu_role, nu_school, u_name))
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
                        sql = "INSERT INTO users VALUES (?, ?, ?, ?)"
                        c.execute(sql, (au_name, au_pwd, au_role, au_school))
                        conn.commit()
                        st.success("添加成功")
                        st.rerun()
                    except:
                        st.error("账号已存在")
        conn.close()

    with tab6:
        st.subheader("门户与链接管理")
        st.info("用于控制教师、管理者、学生登录后，是否可以通过问卷星填写。")
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        
        c.execute("SELECT role, title, link, is_active FROM external_links")
        links = c.fetchall()
        for l in links:
            col1, col2, col3, col4 = st.columns([2, 4, 1, 1])
            status = "已启用" if l[3] == 1 else "已禁用"
            col1.write(f"**{l[0]}** ({status})")
            col2.write(f"{l[1]}: {l[2]}")
            if col3.button("编辑", key=f"edit_l_{l[0]}"):
                st.session_state.edit_link = l
                st.rerun()
            if col4.button("删除", key=f"del_l_{l[0]}"):
                sql = "DELETE FROM external_links WHERE role=?"
                c.execute(sql, (l[0],))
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
                    sql = "UPDATE external_links SET title=?, link=?, is_active=? WHERE role=?"
                    c.execute(sql, (ne_title, ne_link, 1 if ne_active else 0, e_role))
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
                    sql = "INSERT OR REPLACE INTO external_links (role, title, link, is_active) VALUES (?, ?, ?, ?)"
                    c.execute(sql, (al_role, al_title, al_link, 1 if al_active else 0))
                    conn.commit()
                    st.rerun()
        conn.close()

# ================= 答题端 =================
elif st.session_state.role in ["中小学教师", "教学管理者", "学生"]:
    st.sidebar.success(f"当前身份：{st.session_state.role}")
    if st.sidebar.button("退出登录"):
        st.session_state.clear()
        st.rerun()

    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute("SELECT title, link FROM external_links WHERE role=? AND is_active=1", (st.session_state.role,))
    ext_link = c.fetchone()

    if st.session_state.page == "home":
        st.title("中小学教学数字化转型成熟度评估系统")
        st.write(f"当前身份：{st.session_state.role} ( {st.session_state.school} )")
        st.divider()
        
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("填写正式问卷", type="primary", use_container_width=True):
                st.session_state.page = "form"
                st.rerun()
        with col2:
            if st.button("查看我的答卷与评估结果", use_container_width=True):
                st.info("记录查询功能后续开发。")
        if ext_link:
            with col3:
                st.link_button(ext_link[0], ext_link[1], use_container_width=True)

    elif st.session_state.page == "form":
        if st.button("返回主页"):
            st.session_state.page = "home"
            st.rerun()

        st.title("评估问卷填报")
        
        c.execute("SELECT section_name, intro_text FROM sections WHERE role=?", (st.session_state.role,))
        sections = c.fetchall()
        
        with st.form("answer_form"):
            answers_to_save = []
            for sec_name, intro in sections:
                st.header(sec_name)
                if intro:
                    st.info(intro)
                
                c.execute("SELECT id, title, q_type, options FROM questions WHERE role=? AND section_name=? AND status='active'", (st.session_state.role, sec_name))
                questions = c.fetchall()
                
                for q_id, q_title, q_type, q_opts in questions:
                    st.write(f"**{q_title}**")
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
                sql = "INSERT INTO answers (username, school, role, q_id, answer, time) VALUES (?, ?, ?, ?, ?, ?)"
                for q_id, ans in answers_to_save:
                    c.execute(sql, (st.session_state.user, st.session_state.school, st.session_state.role, q_id, str(ans), now))
                conn.commit()
                st.success("问卷提交成功！")
                st.session_state.page = "home"
                st.rerun()
    conn.close()

# ================= 负责人材料端 =================
elif st.session_state.role == "负责人":
    st.sidebar.success(f"当前身份：负责人 ({st.session_state.school})")
    if st.sidebar.button("退出登录"):
        st.session_state.clear()
        st.rerun()

    st.title("佐证材料提交")
    st.info("尊敬的学校领导、负责老师：您好！为评估贵校教学数字化转型成熟度水平，特邀请贵校在测评平台上提交佐证材料。请对照下方清单准备，分项提交。课题组郑重承诺，所有提交材料仅用于本次教育科学研究并严格保密。")

    col1, col2 = st.columns(2)
    school_name = col1.text_input("学校名称", value=st.session_state.school, disabled=True)
    region = col2.text_input("所在地区", placeholder="例如：陕西省西安市雁塔区")
    col3, col4 = st.columns(2)
    contact = col3.text_input("联系人及联系方式", placeholder="姓名 手机号/微信号")
    note = col4.text_input("补充说明", placeholder="例如：部分材料涉密，已做脱敏处理")

    st.divider()
    st.subheader("按清单上传材料")
    st.caption("支持 docx, pdf, 图片等。可分批提交，未备齐的项目可留空，后续再次提交即可。")

    checklist = [
        {"id": 1, "title": "转型规划文本", "desc": "学校近三年制定的教学数字化转型规划文本，需包含明确的愿景、目标与定位。"},
        {"id": 2, "title": "实施方案与任务分解表", "desc": "推进该规划的具体实施方案与任务分解表，需标明阶段划分、时间节点与责任部门。"},
        {"id": 3, "title": "监测报告与修订记录", "desc": "近期的规划实施监测报告、年度总结或修订记录，证明学校存在常态化的监测与动态调整机制。"},
        {"id": 4, "title": "网络环境技术参数", "desc": "学校网络环境技术参数清单（如出口带宽、校园网覆盖率），如有近期网络测速截图请一并提供。"},
        {"id": 5, "title": "新型教学空间清单与照片", "desc": "智慧教室、创客空间等新型教学空间的建设清单与实景照片，并附带近一学期的空间使用排课表。"},
        {"id": 6, "title": "师生终端设备台账", "desc": "师生教学终端设备台账，列明当前的师机比、生机比以及主要设备的更新周期。"},
        {"id": 7, "title": "运维制度与报修台账", "desc": "学校设施设备运维管理制度文件，以及近一个月的报修处理台账记录。"},
        {"id": 8, "title": "数据采集标准与学情分析样例", "desc": "教与学数据采集标准与管理制度文件，并附上1-2份基于平台数据生成的学情分析报告样例。"},
        {"id": 9, "title": "数据安全与隐私保护", "desc": "教与学数据安全与隐私保护管理制度、伦理审查机制文件，以及近期的数据安全培训记录。"},
        {"id": 10, "title": "弹性排课与跨班级管理", "desc": "学校弹性排课、跨班级/跨年级教学管理的制度文件及本学期的实际排课运行台账。"}
    ]

    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    
    c.execute("SELECT id, file_category, filename, time FROM files WHERE school=?", (st.session_state.school,))
    uploaded_records = {row[1]: {"id": row[0], "filename": row[2], "time": row[3]} for row in c.fetchall()}

    for item in checklist:
        cat_name = item["title"]
        st.markdown(f"**{item['id']}. {cat_name}**")
        st.caption(item["desc"])
        
        if cat_name in uploaded_records:
            rec = uploaded_records[cat_name]
            c1, c2, c3 = st.columns([4, 3, 2])
            c1.success(f"已提交：{rec['filename']}")
            c2.caption(f"上传时间：{rec['time']}")
            
            if c3.button("撤回重传", key=f"del_{cat_name}"):
                sql = "DELETE FROM files WHERE id=?"
                c.execute(sql, (rec['id'],))
                conn.commit()
                filepath = os.path.join("uploads", rec['filename'])
                if os.path.exists(filepath):
                    os.remove(filepath)
                st.success("已撤回，请重新上传。")
                st.rerun()
        else:
            uploaded_file = st.file_uploader(f"上传 {cat_name}", key=f"up_{cat_name}")
            if uploaded_file is not None:
                if st.button(f"确认提交该文件", key=f"btn_{cat_name}", type="primary"):
                    if not os.path.exists("uploads"): 
                        os.makedirs("uploads")
                    filepath = os.path.join("uploads", uploaded_file.name)
                    with open(filepath, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    
                    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    sql = "INSERT INTO files (username, school, region, contact, file_category, filename, time) VALUES (?, ?, ?, ?, ?, ?, ?)"
                    c.execute(sql, (st.session_state.user, st.session_state.school, region, contact, cat_name, uploaded_file.name, now))
                    conn.commit()
                    st.success(f"「{cat_name}」上传成功！")
                    st.rerun()
        st.write("") 
    conn.close()            status = "已启用" if l[3] == 1 else "已禁用"
            col1.write(f"**{l[0]}** ({status})")
            col2.write(f"{l[1]}: {l[2]}")
            if col3.button("编辑", key=f"edit_l_{l[0]}"):
                st.session_state.edit_link = l
                st.rerun()
            if col4.button("删除", key=f"del_l_{l[0]}"):
                sql = "DELETE FROM external_links WHERE role=?"
                c.execute(sql, (l[0],))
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
                    sql = "UPDATE external_links SET title=?, link=?, is_active=? WHERE role=?"
                    c.execute(sql, (ne_title, ne_link, 1 if ne_active else 0, e_role))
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
                    sql = "INSERT OR REPLACE INTO external_links (role, title, link, is_active) VALUES (?, ?, ?, ?)"
                    c.execute(sql, (al_role, al_title, al_link, 1 if al_active else 0))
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
            sql = "INSERT INTO answers (username, school, role, q_id, answer, time) VALUES (?, ?, ?, ?, ?, ?)"
            for q_id, ans in answers_to_save:
                c.execute(sql, (st.session_state.user, st.session_state.school, st.session_state.role, q_id, str(ans), now))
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
    st.info("尊敬的学校领导、负责老师：您好！为评估贵校教学数字化转型成熟度水平，特邀请贵校在测评平台上提交佐证材料。请对照下方清单准备，分项提交。课题组郑重承诺，所有提交材料仅用于本次教育科学研究并严格保密。")

    col1, col2 = st.columns(2)
    school_name = col1.text_input("学校名称", value=st.session_state.school, disabled=True)
    region = col2.text_input("所在地区", placeholder="例如：陕西省西安市雁塔区")
    col3, col4 = st.columns(2)
    contact = col3.text_input("联系人及联系方式", placeholder="姓名 手机号/微信号")
    note = col4.text_input("补充说明", placeholder="例如：部分材料涉密，已做脱敏处理")

    st.divider()
    st.subheader("按清单上传材料")
    st.caption("支持 docx, pdf, 图片等。可分批提交，未备齐的项目可留空，后续再次提交即可。")

    checklist = [
        {"id": 1, "title": "转型规划文本", "desc": "学校近三年制定的教学数字化转型规划文本，需包含明确的愿景、目标与定位。"},
        {"id": 2, "title": "实施方案与任务分解表", "desc": "推进该规划的具体实施方案与任务分解表，需标明阶段划分、时间节点与责任部门。"},
        {"id": 3, "title": "监测报告与修订记录", "desc": "近期的规划实施监测报告、年度总结或修订记录，证明学校存在常态化的监测与动态调整机制。"},
        {"id": 4, "title": "网络环境技术参数", "desc": "学校网络环境技术参数清单（如出口带宽、校园网覆盖率），如有近期网络测速截图请一并提供。"},
        {"id": 5, "title": "新型教学空间清单与照片", "desc": "智慧教室、创客空间等新型教学空间的建设清单与实景照片，并附带近一学期的空间使用排课表。"},
        {"id": 6, "title": "师生终端设备台账", "desc": "师生教学终端设备台账，列明当前的师机比、生机比以及主要设备的更新周期。"},
        {"id": 7, "title": "运维制度与报修台账", "desc": "学校设施设备运维管理制度文件，以及近一个月的报修处理台账记录。"},
        {"id": 8, "title": "数据采集标准与学情分析样例", "desc": "教与学数据采集标准与管理制度文件，并附上1-2份基于平台数据生成的学情分析报告样例。"},
        {"id": 9, "title": "数据安全与隐私保护", "desc": "教与学数据安全与隐私保护管理制度、伦理审查机制文件，以及近期的数据安全培训记录。"},
        {"id": 10, "title": "弹性排课与跨班级管理", "desc": "学校弹性排课、跨班级/跨年级教学管理的制度文件及本学期的实际排课运行台账。"}
    ]

    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    
    c.execute("SELECT id, file_category, filename, time FROM files WHERE school=?", (st.session_state.school,))
    uploaded_records = {row[1]: {"id": row[0], "filename": row[2], "time": row[3]} for row in c.fetchall()}

    for item in checklist:
        cat_name = item["title"]
        st.markdown(f"**{item['id']}. {cat_name}**")
        st.caption(item["desc"])
        
        if cat_name in uploaded_records:
            rec = uploaded_records[cat_name]
            c1, c2, c3 = st.columns([4, 3, 2])
            c1.success(f"已提交：{rec['filename']}")
            c2.caption(f"上传时间：{rec['time']}")
            
            if c3.button("撤回重传", key=f"del_{cat_name}"):
                sql = "DELETE FROM files WHERE id=?"
                c.execute(sql, (rec['id'],))
                conn.commit()
                filepath = os.path.join("uploads", rec['filename'])
                if os.path.exists(filepath):
                    os.remove(filepath)
                st.success("已撤回，请重新上传。")
                st.rerun()
        else:
            uploaded_file = st.file_uploader(f"上传 {cat_name}", key=f"up_{cat_name}")
            if uploaded_file is not None:
                if st.button(f"确认提交该文件", key=f"btn_{cat_name}", type="primary"):
                    if not os.path.exists("uploads"): 
                        os.makedirs("uploads")
                    filepath = os.path.join("uploads", uploaded_file.name)
                    with open(filepath, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    
                    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    sql = "INSERT INTO files (username, school, region, contact, file_category, filename, time) VALUES (?, ?, ?, ?, ?, ?, ?)"
                    c.execute(sql, (st.session_state.user, st.session_state.school, region, contact, cat_name, uploaded_file.name, now))
                    conn.commit()
                    st.success(f"「{cat_name}」上传成功！")
                    st.rerun()
        st.write("") # 给每个卡片加个空行保持距离
    conn.close()
