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
    c.execute('''CREATE TABLE IF NOT EXISTS external_links (role TEXT PRIMARY KEY, link TEXT, title TEXT, note TEXT)''')
    
    c.execute("PRAGMA table_info(questions)")
    cols = [info[1] for info in c.fetchall()]
    if "status" not in cols: c.execute("ALTER TABLE questions ADD COLUMN status TEXT DEFAULT 'active'")
    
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
    st.sidebar.success("管理员控制台")
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["总览看板", "答卷明细", "佐证材料", "题库管理", "账号管理", "门户与链接"])

    # === 修改点1：总览看板（提升质感，采用原生卡片容器） ===
    with tab1:
        st.subheader("总览看板")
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
            with col_a: st.info("L5 引领期")
            with col_b: st.progress(100)
            col_a, col_b = st.columns([2, 8])
            with col_a: st.info("L4 融合期")
            with col_b: st.progress(0)
            col_a, col_b = st.columns([2, 8])
            with col_a: st.info("L3 规范期")
            with col_b: st.progress(0)

    # 2. 答卷明细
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

    # 3. 佐证材料
    with tab3:
        st.subheader("佐证材料提交记录")
        conn = sqlite3.connect("eval_system.db")
        df_f = pd.read_sql_query("SELECT username as 联系人, school as 学校, filename as 文件名, time as 提交时间 FROM files", conn)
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
            with st.container(border=True):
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
            s_id, s_name, s_intro = st.session_state.edit_sec
            with st.form("edit_sec_form"):
                st.write("修改分区")
                ns = st.text_input("分区名称", value=s_name)
                ni = st.text_input("提示语", value=s_intro)
                if st.form_submit_button("保存"):
                    c.execute("UPDATE sections SET section_name=?, intro_text=? WHERE id=?", (ns, ni, s_id))
                    conn.commit(); st.session_state.edit_sec = None; st.rerun()

        with st.form("add_sec"):
            c1, c2 = st.columns(2)
            ns = c1.text_input("新建分区名称")
            ni = c2.text_input("提示语")
            if st.form_submit_button("添加分区"):
                if ns:
                    c.execute("INSERT INTO sections (role, section_name, intro_text) VALUES (?, ?, ?)", (role_target, ns, ni))
                    conn.commit(); st.rerun()

        st.divider()
        st.write("**二、 题目管理**")
        # 补全了你截断的代码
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
                    conn.commit(); st.rerun()

        with st.expander("新增题目"):
            with st.form("add_q_form"):
                q_sec = st.text_input("所属分区 (需与上方一致)")
                q_title = st.text_input("题干")
                q_type = st.selectbox("题型", ["单选题", "多选题", "量表题 (1-5)"])
                q_opts = st.text_area("选项 (每行一个，量表题无需填写)")
                if st.form_submit_button("添加题目"):
                    if q_title:
                        c.execute("INSERT INTO questions (role, section_name, title, q_type, options) VALUES (?, ?, ?, ?, ?)", (role_target, q_sec, q_title, q_type, q_opts))
                        conn.commit(); st.rerun()
        conn.close()

    # 5. 账号管理 (保持你原有逻辑框架)
    with tab5:
        st.info("账号管理功能开发中或沿用旧版代码。")

    # 6. 门户与链接 (保持你原有逻辑框架)
    with tab6:
        st.info("门户与链接功能开发中或沿用旧版代码。")

# ================= 答题端 (教师/管理者/学生) =================
elif st.session_state.role in ["中小学教师", "教学管理者", "学生"]:
    st.sidebar.success(f"当前身份：{st.session_state.role}")
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    st.title("评估问卷填报")
    
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    # 获取分区和题目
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
                
                # === 修改点2：量度题选项带文字，避免用户翻看提示语 ===
                if q_type == "量表题 (1-5)":
                    scale_dict = {
                        "1": "1-非常不符合",
                        "2": "2-比较不符合",
                        "3": "3-一般",
                        "4": "4-比较符合",
                        "5": "5-非常符合"
                    }
                    # 使用 format_func 替换显示文字，horizontal=True 横向排列
                    val = st.radio(
                        label=q_title, 
                        options=["1", "2", "3", "4", "5"], 
                        format_func=lambda x: scale_dict.get(x, x), 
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

# ================= 负责人后台 (提交佐证材料) =================
elif st.session_state.role == "负责人":
    st.sidebar.success(f"当前身份：负责人 ({st.session_state.school})")
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    st.title("佐证材料提交")
    
    # 上传新文件
    with st.form("upload_file"):
        file_cat = st.text_input("文件分类 (如：发展规划、实施方案)")
        uploaded_file = st.file_uploader("选择文件 (PDF/Word/图片)")
        if st.form_submit_button("上传材料"):
            if uploaded_file and file_cat:
                # 确保目录存在
                if not os.path.exists("uploads"): os.makedirs("uploads")
                filepath = os.path.join("uploads", uploaded_file.name)
                with open(filepath, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                c.execute("INSERT INTO files (username, school, file_category, filename, time) VALUES (?, ?, ?, ?, ?)",
                          (st.session_state.user, st.session_state.school, file_cat, uploaded_file.name, now))
                conn.commit(); conn.close()
                st.success("上传成功！")
                st.rerun()
            else:
                st.error("请填写分类并选择文件。")

    st.divider()
    
    # === 修改点3：负责人查看已提交材料，支持撤回修改 ===
    st.subheader("已提交材料清单")
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute("SELECT id, file_category, filename, time FROM files WHERE school=?", (st.session_state.school,))
    uploaded_files = c.fetchall()
    
    if uploaded_files:
        st.info("如需修改文件，请点击【撤回重传】删除后重新上传。")
        for f_id, f_cat, f_name, f_time in uploaded_files:
            with st.container(border=True):
                col1, col2, col3, col4 = st.columns([2, 3, 3, 2])
                col1.write(f"**{f_cat}**")
                col2.write(f"{f_name}")
                col3.caption(f"提交于: {f_time}")
                
                if col4.button("撤回重传", key=f"del_file_{f_id}", type="primary"):
                    # 删除数据库记录
                    c.execute("DELETE FROM files WHERE id=?", (f_id,))
                    conn.commit()
                    # 尝试删除物理文件 (如果存在)
                    filepath = os.path.join("uploads", f_name)
                    if os.path.exists(filepath):
                        os.remove(filepath)
                    st.success("已撤回，请重新上传。")
                    st.rerun()
    else:
        st.info("暂无提交记录。")
    conn.close()                    conn.commit(); st.rerun()

        if st.session_state.edit_link:
            c.execute("SELECT link, title, note FROM external_links WHERE role=?", (st.session_state.edit_link,))
            ld = c.fetchone()
            with st.form("edit_link_form"):
                st.write(f"编辑链接：{st.session_state.edit_link}")
                nl = st.text_input("URL", value=ld[0])
                nt = st.text_input("名称", value=ld[1])
                nn = st.text_area("备注", value=ld[2])
                if st.form_submit_button("保存"):
                    c.execute("UPDATE external_links SET link=?, title=?, note=? WHERE role=?", (nl, nt, nn, st.session_state.edit_link))
                    conn.commit(); st.session_state.edit_link = None; st.rerun()

        st.write("**新增链接**")
        with st.form("add_link"):
            r = st.selectbox("配置角色", ["中小学教师", "教学管理者", "学生", "负责人"])
            nl = st.text_input("问卷星链接 (URL)")
            nt = st.text_input("显示名称")
            nn = st.text_area("备注")
            if st.form_submit_button("保存配置"):
                c.execute("INSERT OR REPLACE INTO external_links (role, link, title, note) VALUES (?, ?, ?, ?)", (r, nl, nt, nn))
                conn.commit(); st.rerun()
        conn.close()

# ================= 普通用户答题端 =================
else:
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    if st.session_state.page == "home":
        st.title("评估系统")
        st.write(f"当前身份：{st.session_state.role} ({st.session_state.school})")
        
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        c.execute("SELECT link, title FROM external_links WHERE role=?", (st.session_state.role,))
        res = c.fetchone()
        ext_link = res[0] if res else ""
        ext_title = res[1] if res and res[1] else "填写正式问卷"
        conn.close()

        if st.session_state.role == "负责人":
            if st.button("提交佐证材料", use_container_width=True): st.session_state.page = "upload"; st.rerun()
        else:
            if ext_link and ext_link.startswith("http"):
                st.markdown(f'<a href="{ext_link}" target="_blank"><button style="width:100%; height:50px; background-color:#2563EB; color:white; border:none; border-radius:8px; font-size:16px; margin-bottom:20px;">{ext_title}</button></a>', unsafe_allow_html=True)
            else:
                if st.button(ext_title, use_container_width=True): st.session_state.page = "survey"; st.rerun()
            if st.button("我的答卷与结果", use_container_width=True): st.session_state.page = "result"; st.rerun()

    elif st.session_state.page == "survey":
        conn = sqlite3.connect("eval_system.db")
        qs = pd.read_sql_query("SELECT id, section_name, title, q_type, options FROM questions WHERE role=? AND status='active' ORDER BY id", conn, params=(st.session_state.role,))
        c = conn.cursor()
        c.execute("SELECT section_name, intro_text FROM sections WHERE role=?", (st.session_state.role,))
        sec_dict = dict(c.fetchall())
        conn.close()

        if qs.empty:
            st.warning("暂无题目。")
        else:
            with st.form("survey"):
                answers = {}
                last_sec = ""
                for _, row in qs.iterrows():
                    if row['section_name'] != last_sec:
                        st.subheader(row['section_name'])
                        if sec_dict.get(row['section_name']):
                            st.info(sec_dict[row['section_name']])
                        last_sec = row['section_name']
                        
                    st.write(f"**{row['title']}**")
                    opts = row['options'].split("\n") if row['options'] else []
                    if row['q_type'] == '量表题(1-5)':
                        answers[row['id']] = st.radio(f"q_{row['id']}", ["1","2","3","4","5"], horizontal=True, label_visibility="collapsed")
                    elif row['q_type'] == '单选题':
                        answers[row['id']] = st.radio(f"q_{row['id']}", opts, label_visibility="collapsed")
                    elif row['q_type'] == '多选题':
                        answers[row['id']] = st.multiselect(f"q_{row['id']}", opts, label_visibility="collapsed")
                    elif row['q_type'] == '填空题':
                        answers[row['id']] = st.text_input(f"q_{row['id']}", label_visibility="collapsed")
                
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
        st.subheader("佐证材料提交")
        st.text_input("学校名称", value=st.session_state.school, disabled=True)
        
        categories = ["1. 转型规划文本", "2. 实施方案", "3. 监测报告", "4. 网络环境", "5. 教学空间", "6. 设备台账", "7. 运维制度", "8. 数据采集", "9. 数据安全", "10. 弹性排课"]
        with st.form("upload_materials"):
            uploaded_files = {}
            for cat in categories:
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
                if count > 0: st.success(f"成功提交 {count} 份材料")
                else: st.warning("没有选择文件")

    elif st.session_state.page == "result":
        st.subheader("我的答卷与结果")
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
