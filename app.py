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
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, dimension TEXT, title TEXT, q_type TEXT, options TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, file_category TEXT, filename TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS intros (role TEXT PRIMARY KEY, content TEXT)''')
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
    
    # 初始化指导语
    c.execute("SELECT COUNT(*) FROM intros")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO intros VALUES (?, ?)", [
            ("中小学教师", "尊敬的老师：您好！为了解中小学教学数字化转型成熟度情况，特邀请您填写本问卷。"),
            ("教学管理者", "尊敬的领导：您好！为了解中小学教学数字化转型成熟度情况，特邀请您填写本问卷。"),
            ("学生", "亲爱的同学：你好！为了解中小学教学数字化转型情况，特邀请你填写本问卷。"),
            ("负责人", "尊敬的学校领导、负责老师：您好！为评估贵校教学数字化转型成熟度水平，特邀请贵校在此提交佐证材料。")
        ])
        
    # 插入默认题目（带老师截图的分区名字）
    c.execute("SELECT COUNT(*) FROM questions")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO questions (role, dimension, title, q_type, options) VALUES (?, ?, ?, ?, ?)", [
            ("中小学教师", "第一部分 基本情况", "1. 您的性别：", "单选题", "男\n女"),
            ("中小学教师", "第二部分 中小学教学数字化转型成熟度情况", "1. 我了解学校的教学数字化转型规划，并且觉得它符合我的日常教学实际。", "量表题(1-5)", ""),
            ("中小学教师", "第二部分 中小学教学数字化转型成熟度情况", "2. 学校推进教学数字化转型的步骤很清晰，责任分工明确。", "量表题(1-5)", "")
        ])
    
    conn.commit(); conn.close()
init_db()

# ================= 状态管理 =================
if "login" not in st.session_state: st.session_state.login = False
if "page" not in st.session_state: st.session_state.page = "home"

# ================= 登录页 =================
if not st.session_state.login:
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("<div class='big-card' style='text-align:center;'><h3>账号登录</h3><p style='color:gray;'>请使用课题组发放的账号登录</p></div>", unsafe_allow_html=True)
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

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["总览看板", "答卷明细", "佐证材料", "题库与指导语", "账号管理", "导入答卷/材料"])

    # ============ Tab 1: 总览看板 ============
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
            st.markdown(f"<div class='metric-card'><div class='metric-value'>0</div><div class='metric-label'>待生成AI分析</div></div>", unsafe_allow_html=True)

        st.markdown("""
        <div class='big-card'>
            <h4 style='margin-top:0;'>分身份统计</h4>
            <table class='simple-table'>
                <tr><th>身份</th><th>样本数</th><th>平均综合得分</th><th>说明</th></tr>
                <tr><td>中小学教师</td><td>1</td><td>85.0</td><td>问卷1（教师版）</td></tr>
                <tr><td>教学管理者</td><td>0</td><td>0.0</td><td>问卷2（管理者版）</td></tr>
                <tr><td>学生</td><td>0</td><td>0.0</td><td>问卷3（学生版）</td></tr>
            </table>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("""
        <div class='big-card'>
            <h4 style='margin-top:0;'>成熟度等级分布</h4>
            <div style='margin-top:20px;'>
                <div style='display:flex; align-items:center; margin-bottom:12px;'>
                    <div style='background:#0F766E; color:white; padding:4px 10px; border-radius:12px; font-size:12px; width:100px; text-align:center;'>L5 引领期</div>
                    <div style='flex-grow:1; margin:0 15px; background:#E2E8F0; height:12px; border-radius:6px;'><div style='width:100%; background:#0F766E; height:100%; border-radius:6px;'></div></div>
                    <span style='font-size:14px; color:#475569;'>1 份</span>
                </div>
                <div style='display:flex; align-items:center; margin-bottom:12px;'>
                    <div style='background:#2563EB; color:white; padding:4px 10px; border-radius:12px; font-size:12px; width:100px; text-align:center;'>L4 融合期</div>
                    <div style='flex-grow:1; margin:0 15px; background:#E2E8F0; height:12px; border-radius:6px;'><div style='width:0%; background:#2563EB; height:100%; border-radius:6px;'></div></div>
                    <span style='font-size:14px; color:#475569;'>0 份</span>
                </div>
                <div style='display:flex; align-items:center; margin-bottom:12px;'>
                    <div style='background:#9333EA; color:white; padding:4px 10px; border-radius:12px; font-size:12px; width:100px; text-align:center;'>L3 规范期</div>
                    <div style='flex-grow:1; margin:0 15px; background:#E2E8F0; height:12px; border-radius:6px;'><div style='width:0%; background:#9333EA; height:100%; border-radius:6px;'></div></div>
                    <span style='font-size:14px; color:#475569;'>0 份</span>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ============ Tab 2: 答卷明细 ============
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

    # ============ Tab 3: 佐证材料 ============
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

    # ============ Tab 4: 题库与指导语 ============
    with tab4:
        st.markdown("<div class='big-card'><h4>题库与指导语管理</h4>", unsafe_allow_html=True)
        role_target = st.radio("身份", ["中小学教师", "教学管理者", "学生"], horizontal=True)
        
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        c.execute("SELECT content FROM intros WHERE role=?", (role_target,))
        current_intro = c.fetchone()
        current_intro = current_intro[0] if current_intro else ""
        conn.close()

        new_intro = st.text_area("修改该身份问卷的指导语", value=current_intro, height=100)
        if st.button("保存指导语"):
            conn = sqlite3.connect("eval_system.db")
            c = conn.cursor()
            c.execute("UPDATE intros SET content=? WHERE role=?", (new_intro, role_target))
            conn.commit(); conn.close()
            st.success("指导语已保存！")

        st.divider()
        conn = sqlite3.connect("eval_system.db")
        # 从已有题目里提取分区，作为下拉选项
        c = conn.cursor()
        c.execute("SELECT DISTINCT dimension FROM questions WHERE role=?", (role_target,))
        existing_dims = [row[0] for row in c.fetchall() if row[0]]
        if not existing_dims:
            existing_dims = ["第一部分 基本情况", "第二部分 中小学教学数字化转型成熟度情况"]
            
        df_q = pd.read_sql_query(f"SELECT id as 题号, dimension as 分区, title as 题干, q_type as 题型 FROM questions WHERE role='{role_target}'", conn)
        conn.close()
        
        if not df_q.empty:
            st.dataframe(df_q, use_container_width=True)
        else:
            st.warning("题库为空，请添加题目。")
            
        with st.form("add_q"):
            st.write("**新增题目**")
            c1, c2 = st.columns(2)
            # 🔥 这里就是你要的功能：拉取已有的分区作为下拉框，或者手动输入新的
            selected_dim = c1.selectbox("选择已有分区", existing_dims)
            new_dim = c1.text_input("或者输入新分区（留空则使用上面的）")
            
            new_type = c2.selectbox("题型", ["单选题", "多选题", "量表题(1-5)", "填空题"])
            new_title = st.text_input("题干")
            new_opts = st.text_area("选项（每行一个，量表题不需要填）")
            
            if st.form_submit_button("新增题目"):
                if new_title:
                    final_dim = new_dim if new_dim.strip() else selected_dim
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    c.execute("INSERT INTO questions (role, dimension, title, q_type, options) VALUES (?, ?, ?, ?, ?)", (role_target, final_dim, new_title, new_type, new_opts))
                    conn.commit(); conn.close()
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # ============ Tab 5: 账号管理 ============
    with tab5:
        st.markdown("<div class='big-card'><h4>账号管理</h4>", unsafe_allow_html=True)
        st.write("默认固定账号已自动创建（密码 223322）。新增账号后把账号与密码发给填答者即可。")
        
        with st.form("add_user"):
            st.write("**新增单个账号**")
            c1, c2 = st.columns(2)
            u_name = c1.text_input("账号")
            u_pwd = c2.text_input("密码 (留空则223322)", value="223322")
            u_role = st.selectbox("身份", ["中小学教师", "教学管理者", "学生", "负责人"])
            u_school = st.text_input("学校")
            
            if st.form_submit_button("创建账号"):
                if u_name:
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    try:
                        c.execute("INSERT INTO users VALUES (?, ?, ?, ?)", (u_name, u_pwd, u_role, u_school))
                        conn.commit()
                        st.success("创建成功")
                    except:
                        st.error("账号已存在")
                    conn.close()
                    st.rerun()
                    
        st.divider()
        st.write("**当前账号列表**")
        conn = sqlite3.connect("eval_system.db")
        df_all_u = pd.read_sql_query("SELECT username as 账号, role as 身份, school as 学校 FROM users", conn)
        conn.close()
        st.dataframe(df_all_u, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # ============ Tab 6: 导入答卷/材料 ============
    with tab6:
        st.markdown("<div class='big-card'><h4>导入答卷与佐证材料</h4>", unsafe_allow_html=True)
        st.write("用于“方向二”：如果使用问卷星收集数据，可在此配置链接并导入表格。")
        
        st.write("**① 配置外部问卷链接**")
        role_link = st.selectbox("配置角色", ["中小学教师", "教学管理者", "学生", "负责人"], key="link_role")
        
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

# ================= 普通用户端 =================
else:
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><div class='nav-text'>中小学教学数字化转型评估系统</div><div class='nav-right'>当前身份：{st.session_state.role} ({st.session_state.school})</div></div>", unsafe_allow_html=True)
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    if st.session_state.page == "home":
        st.markdown(f"<div class='big-card'><h2 style='text-align:center;'>评估系统</h2><p style='text-align:center; color:#64748B;'>当前身份：{st.session_state.role} ({st.session_state.school})</p><br>", unsafe_allow_html=True)
        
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
        st.write("请按以下清单分类上传佐证材料（支持Word/PDF/图片/压缩包）。")
        
        categories = ["1. 转型规划文本", "2. 实施方案与任务分解表", "3. 监测报告与修订记录", "4. 网络环境技术参数", "5. 新型教学空间清单与照片", "6. 师生终端设备台账", "7. 运维制度与报修台账", "8. 数据采集标准与学情分析样例", "9. 数据安全与隐私保护", "10. 弹性排课与跨班级管理"]
        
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
                        c.execute("INSERT INTO files (username, school, file_category, filename, time) VALUES (?, ?, ?, ?, ?)", 
                                  (st.session_state.user, st.session_state.school, cat, file.name, now))
                        count += 1
                conn.commit(); conn.close()
                if count > 0: st.success(f"成功提交 {count} 份材料！")
                else: st.warning("没有选择文件")
        st.markdown("</div>", unsafe_allow_html=True)

    elif st.session_state.page == "survey":
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        c.execute("SELECT content FROM intros WHERE role=?", (st.session_state.role,))
        intro = c.fetchone()
        intro = intro[0] if intro else ""
        qs = pd.read_sql_query("SELECT id, dimension, title, q_type, options FROM questions WHERE role=? ORDER BY id", conn, params=(st.session_state.role,))
        conn.close()

        st.markdown(f"<div class='big-card'><h3>评估问卷</h3><p style='color:#475569;'>{intro}</p></div>", unsafe_allow_html=True)
        
        if qs.empty:
            st.warning("暂无题目")
        else:
            with st.form("survey"):
                answers = {}
                last_section = ""
                for _, row in qs.iterrows():
                    # 🔥 这里实现了：遇到新分区，自动打印分区大标题
                    if row['dimension'] != last_section:
                        st.markdown(f"<div class='section-title'>{row['dimension']}</div>", unsafe_allow_html=True)
                        last_section = row['dimension']
                        
                    st.markdown(f"<div class='big-card'><b>{row['title']}</b>", unsafe_allow_html=True)
                    opts = row['options'].split("\n") if row['options'] else []
                    if row['q_type'] == '量表题(1-5)':
                        answers[row['id']] = st.radio("", ["1","2","3","4","5"], horizontal=True, key=f"q_{row['id']}")
                    elif row['q_type'] == '单选题':
                        answers[row['id']] = st.radio("", opts, key=f"q_{row['id']}")
                    elif row['q_type'] == '多选题':
                        answers[row['id']] = st.multiselect("", opts, key=f"q_{row['id']}")
                    elif row['q_type'] == '填空题':
                        answers[row['id']] = st.text_input("", key=f"q_{row['id']}")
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
                    st.session_state.page = "result"
                    st.rerun()

    elif st.session_state.page == "result":
        st.markdown("<div class='big-card'><h4>评估结果</h4><p>您的答卷已提交至后台。</p>", unsafe_allow_html=True)
        if st.button("返回首页"): st.session_state.page="home"; st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
