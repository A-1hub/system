import streamlit as st
import sqlite3
import pandas as pd
import os
import json
from datetime import datetime
from openai import OpenAI

st.set_page_config(page_title="数字化转型评估系统", layout="wide")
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

# ================= 数据库初始化（强制覆盖旧密码） =================
def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT, school TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, dimension TEXT, title TEXT, q_type TEXT, options TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, filename TEXT, filepath TEXT, time TEXT)''')
    
    # 1. 检查管理员是否存在，不存在则写入 admin/223322
    c.execute("SELECT COUNT(*) FROM users WHERE username='admin'")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO users VALUES ('admin', '223322', '系统管理员', '课题组')")
        
    # 2. 暴力锁死：不管旧数据库里存的是什么，强制把所有非管理员的密码改掉
    c.execute("UPDATE users SET password = '223322' WHERE role != '系统管理员'")
    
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
                
        # 折叠展示快捷密码提示
        with st.expander("默认账号（首次部署后请尽快修改密码）"):
            st.info("系统管理员账号：admin，密码：223322。\n\n其他身份账号请登录后，在「账号管理」中添加。")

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
                    <div class='progress-bg' style='margin:0 10px; flex-grow:1;'></div>
                    <span style='font-size:12px;'>0 份</span>
                </div>
                <div style='display:flex; align-items:center; margin-bottom:8px;'>
                    <div style='background:#9333EA; color:white; padding:2px 10px; border-radius:10px; font-size:12px; width:80px; text-align:center;'>L3 规范期</div>
                    <div class='progress-bg' style='margin:0 10px; flex-grow:1;'></div>
                    <span style='font-size:12px;'>0 份</span>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # 2. 答卷明细
    with tab2:
        st.markdown("<div class='big-card'><h4>答卷明细</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_all = pd.read_sql_query("SELECT a.school as 学校, a.role as 身份, q.title as 题目, a.answer as 得分, a.time as 提交时间 FROM answers a JOIN questions q ON a.q_id=q.id", conn)
        conn.close()
        if not df_all.empty:
            st.dataframe(df_all, use_container_width=True)
            csv = df_all.to_csv(index=False).encode('utf-8-sig')
            st.download_button("导出全部答卷 Excel", csv, "答卷明细.csv", "text/csv")
        else:
            st.info("暂无答卷")
        st.markdown("</div>", unsafe_allow_html=True)

    # 3. 佐证材料
    with tab3:
        st.markdown("<div class='big-card'><h4>佐证材料收集</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_f = pd.read_sql_query("SELECT username as 提交人, filename as 文件名, time as 上传时间 FROM files", conn)
        conn.close()
        if not df_f.empty:
            st.dataframe(df_f, use_container_width=True)
        else:
            st.info("暂无佐证材料")
        st.markdown("</div>", unsafe_allow_html=True)

    # 4. 题库管理
    with tab4:
        st.markdown("<div class='big-card'><h4>题库管理</h4><p style='color:#64748B;'>支持单选题、多选题、量表题、填空题。</p>", unsafe_allow_html=True)
        role_target = st.radio("选择题库", ["中小学教师", "教学管理者", "学生", "负责人"], horizontal=True)
        
        conn = sqlite3.connect("eval_system.db")
        df_q = pd.read_sql_query(f"SELECT id as 题号, dimension as 维度标签, title as 题目, q_type as 题型, options as 选项 FROM questions WHERE role='{role_target}'", conn)
        conn.close()
        
        if df_q.empty:
            st.warning("当前角色暂无题目，请在下方添加。")
        else:
            edited_df = st.data_editor(
                df_q, num_rows="dynamic", use_container_width=True,
                column_config={"题号": st.column_config.NumberColumn(disabled=True), "题型": st.column_config.SelectboxColumn(options=["单选题", "多选题", "量表题", "填空题"], required=True)}
            )
            if st.button("保存修改"):
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                c.execute("DELETE FROM questions WHERE role=?", (role_target,))
                for _, row in edited_df.iterrows():
                    c.execute("INSERT INTO questions (role, dimension, title, q_type, options) VALUES (?, ?, ?, ?, ?)", 
                              (role_target, row['维度标签'], row['题目'], row['题型'], row['选项']))
                conn.commit(); conn.close()
                st.success("题库已保存！")
                st.rerun()
                
        with st.expander("新增单道题目"):
            with st.form("add_q"):
                new_dim = st.text_input("维度标签")
                new_title = st.text_input("题干内容")
                new_type = st.selectbox("题型", ["量表题", "单选题", "多选题", "填空题"])
                new_options = st.text_input("选项 (用英文逗号隔开)")
                if st.form_submit_button("发布"):
                    if new_title:
                        conn = sqlite3.connect("eval_system.db")
                        c = conn.cursor()
                        c.execute("INSERT INTO questions (role, dimension, title, q_type, options) VALUES (?, ?, ?, ?, ?)", (role_target, new_dim, new_title, new_type, new_options))
                        conn.commit(); conn.close()
                        st.success("添加成功")
                        st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # 5. 账号管理
    with tab5:
        st.markdown("<div class='big-card'><h4>账号管理</h4><p style='color:#64748B;'>默认初始密码223322。</p>", unsafe_allow_html=True)
        
        conn = sqlite3.connect("eval_system.db")
        df_users = pd.read_sql_query("SELECT username as 账号, password as 密码, role as 身份, school as 所属学校 FROM users WHERE role != '系统管理员'", conn)
        conn.close()
        
        if not df_users.empty:
            st.dataframe(df_users, use_container_width=True)
        
        with st.expander("新增账号"):
            with st.form("add_user"):
                new_user = st.text_input("账号")
                new_pwd = st.text_input("密码", value="223322")
                new_role = st.selectbox("身份", ["中小学教师", "教学管理者", "学生", "负责人"])
                new_school = st.text_input("所属学校")
                if st.form_submit_button("创建账号"):
                    if new_user and new_pwd and new_school:
                        conn = sqlite3.connect("eval_system.db")
                        c = conn.cursor()
                        try:
                            c.execute("INSERT INTO users (username, password, role, school) VALUES (?, ?, ?, ?)", (new_user, new_pwd, new_role, new_school))
                            conn.commit()
                            st.success(f"账号 {new_user} 创建成功！")
                        except:
                            st.error("该账号已存在！")
                        conn.close()
                        st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # 6. 导入答卷
    with tab6:
        st.markdown("<div class='big-card'><h4>导入答卷与佐证材料</h4><p style='color:#64748B;'>用于问卷星或微信小程序收集后，把导出的表格与材料导入本系统。</p>", unsafe_allow_html=True)
        st.write("1. 导入问卷星答卷 (xlsx/csv)")
        uploaded = st.file_uploader("上传 Excel", type=["xlsx", "csv"])
        if uploaded:
            st.success("文件已读取，系统将自动匹配列名。")
        st.markdown("</div>", unsafe_allow_html=True)

# ================= 普通用户答题 =================
else:
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><div class='nav-text'>中小学教学数字化转型成熟度评估系统</div><div class='nav-right'>当前身份：{st.session_state.role} ({st.session_state.school})</div></div>", unsafe_allow_html=True)
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    if st.session_state.page == "home":
        st.markdown(f"<div class='big-card'><h2 style='text-align:center;'>中小学教学数字化转型成熟度评估系统</h2><p style='text-align:center; color:#64748B;'>当前身份：{st.session_state.role} ({st.session_state.school})</p><br>", unsafe_allow_html=True)
        
        c1, c2, c3 = st.columns(3)
        if c1.button("填写正式问卷", use_container_width=True): st.session_state.page = "survey"; st.rerun()
        if c2.button("我的答卷与评估结果", use_container_width=True): st.session_state.page = "result"; st.rerun()
        
        st.markdown("</div>", unsafe_allow_html=True)
        
    elif st.session_state.page == "survey":
        conn = sqlite3.connect("eval_system.db")
        qs = pd.read_sql_query("SELECT id, dimension, title, q_type, options FROM questions WHERE role=? ORDER BY id", conn, params=(st.session_state.role,))
        conn.close()
        
        if qs.empty:
            st.warning("该身份问卷正在编制中，暂无题目。")
        else:
            with st.form("survey"):
                answers = {}
                for _, row in qs.iterrows():
                    if row['q_type'] == '量表题':
                        st.markdown(f"<div class='big-card'><b>{row['title']}</b> <span class='dim-tag'>{row['dimension']}</span>", unsafe_allow_html=True)
                        answers[row['id']] = st.radio("", ["1","2","3","4","5"], horizontal=True, label_visibility="collapsed", key=f"q_{row['id']}")
                        st.markdown("</div>", unsafe_allow_html=True)
                    else:
                        st.markdown(f"<div class='big-card'><b>{row['title']}</b>", unsafe_allow_html=True)
                        opts = row['options'].split(",") if row['options'] else []
                        if row['q_type'] == '单选题':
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
        st.markdown("### 评估结果")
        st.markdown("""
        <div class='big-card'>
            <div class='circle-score'>
                <div class='circle-inner'>
                    <div class='circle-score-num'>--</div>
                    <div style='font-size:12px; color:#64748B;'>分</div>
                </div>
            </div>
            <p style='color:#64748B; font-size:14px;'>{st.session_state.role} · 评估问卷</p>
            <h2 style='margin-top:5px;'>评估完成</h2>
            <p style='color:#475569;'>您的答卷已提交，数据已进入系统后台。</p>
        </div>
        """, unsafe_allow_html=True)
        
        st.markdown("<div class='big-card'><h4>大模型诊断分析</h4>", unsafe_allow_html=True)
        if st.button("生成 AI 专属诊断报告"):
            with st.spinner("大模型正在阅读答卷..."):
                conn = sqlite3.connect("eval_system.db")
                df_my_ans = pd.read_sql_query("SELECT q.title, a.answer FROM answers a JOIN questions q ON a.q_id=q.id WHERE a.username=?", conn, params=(st.session_state.user,))
                conn.close()
                if not df_my_ans.empty:
                    ans_text = "\n".join([f"题目：{row['title']}，回答：{row['answer']}" for _, row in df_my_ans.iterrows()])
                    prompt = f"你是一位教育数字化专家。请根据以下老师的问卷回答，给出200字左右的专业诊断与建议：\n{ans_text}"
                    try:
                        client = OpenAI(api_key=ZHIPU_API_KEY, base_url="https://open.bigmodel.cn/api/paas/v4/")
                        res = client.chat.completions.create(model="glm-4-flash", messages=[{"role": "user", "content": prompt}], temperature=0.5)
                        st.info(res.choices[0].message.content)
                    except Exception as e:
                        st.error(f"AI 接口调用失败：{e}")
                else:
                    st.warning("未找到您的答卷数据。")
        st.markdown("</div>", unsafe_allow_html=True)
        
        if st.button("返回首页"): st.session_state.page="home"; st.rerun()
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

# ================= 数据库初始化（强制覆盖旧密码） =================
def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT, school TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, dimension TEXT, title TEXT, q_type TEXT, options TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, filename TEXT, filepath TEXT, time TEXT)''')
    
    # 1. 检查管理员是否存在，不存在则写入 admin/223322
    c.execute("SELECT COUNT(*) FROM users WHERE username='admin'")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO users VALUES ('admin', '223322', '系统管理员', '课题组')")
        
    # 2. 暴力锁死：不管旧数据库里存的是什么，强制把所有非管理员的密码改掉
    c.execute("UPDATE users SET password = '223322' WHERE role != '系统管理员'")
    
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
                
        # 折叠展示快捷密码提示
        with st.expander("默认账号（首次部署后请尽快修改密码）"):
            st.info("系统管理员账号：admin，密码：223322。\n\n其他身份账号请登录后，在「账号管理」中添加。")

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
                    <div class='progress-bg' style='margin:0 10px; flex-grow:1;'></div>
                    <span style='font-size:12px;'>0 份</span>
                </div>
                <div style='display:flex; align-items:center; margin-bottom:8px;'>
                    <div style='background:#9333EA; color:white; padding:2px 10px; border-radius:10px; font-size:12px; width:80px; text-align:center;'>L3 规范期</div>
                    <div class='progress-bg' style='margin:0 10px; flex-grow:1;'></div>
                    <span style='font-size:12px;'>0 份</span>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # 2. 答卷明细
    with tab2:
        st.markdown("<div class='big-card'><h4>答卷明细</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_all = pd.read_sql_query("SELECT a.school as 学校, a.role as 身份, q.title as 题目, a.answer as 得分, a.time as 提交时间 FROM answers a JOIN questions q ON a.q_id=q.id", conn)
        conn.close()
        if not df_all.empty:
            st.dataframe(df_all, use_container_width=True)
            csv = df_all.to_csv(index=False).encode('utf-8-sig')
            st.download_button("导出全部答卷 Excel", csv, "答卷明细.csv", "text/csv")
        else:
            st.info("暂无答卷")
        st.markdown("</div>", unsafe_allow_html=True)

    # 3. 佐证材料
    with tab3:
        st.markdown("<div class='big-card'><h4>佐证材料收集</h4>", unsafe_allow_html=True)
        conn = sqlite3.connect("eval_system.db")
        df_f = pd.read_sql_query("SELECT username as 提交人, filename as 文件名, time as 上传时间 FROM files", conn)
        conn.close()
        if not df_f.empty:
            st.dataframe(df_f, use_container_width=True)
        else:
            st.info("暂无佐证材料")
        st.markdown("</div>", unsafe_allow_html=True)

    # 4. 题库管理
    with tab4:
        st.markdown("<div class='big-card'><h4>题库管理</h4><p style='color:#64748B;'>支持单选题、多选题、量表题、填空题。</p>", unsafe_allow_html=True)
        role_target = st.radio("选择题库", ["中小学教师", "教学管理者", "学生", "负责人"], horizontal=True)
        
        conn = sqlite3.connect("eval_system.db")
        df_q = pd.read_sql_query(f"SELECT id as 题号, dimension as 维度标签, title as 题目, q_type as 题型, options as 选项 FROM questions WHERE role='{role_target}'", conn)
        conn.close()
        
        if df_q.empty:
            st.warning("当前角色暂无题目，请在下方添加。")
        else:
            edited_df = st.data_editor(
                df_q, num_rows="dynamic", use_container_width=True,
                column_config={"题号": st.column_config.NumberColumn(disabled=True), "题型": st.column_config.SelectboxColumn(options=["单选题", "多选题", "量表题", "填空题"], required=True)}
            )
            if st.button("保存修改"):
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                c.execute("DELETE FROM questions WHERE role=?", (role_target,))
                for _, row in edited_df.iterrows():
                    c.execute("INSERT INTO questions (role, dimension, title, q_type, options) VALUES (?, ?, ?, ?, ?)", 
                              (role_target, row['维度标签'], row['题目'], row['题型'], row['选项']))
                conn.commit(); conn.close()
                st.success("题库已保存！")
                st.rerun()
                
        with st.expander("新增单道题目"):
            with st.form("add_q"):
                new_dim = st.text_input("维度标签")
                new_title = st.text_input("题干内容")
                new_type = st.selectbox("题型", ["量表题", "单选题", "多选题", "填空题"])
                new_options = st.text_input("选项 (用英文逗号隔开)")
                if st.form_submit_button("发布"):
                    if new_title:
                        conn = sqlite3.connect("eval_system.db")
                        c = conn.cursor()
                        c.execute("INSERT INTO questions (role, dimension, title, q_type, options) VALUES (?, ?, ?, ?, ?)", (role_target, new_dim, new_title, new_type, new_options))
                        conn.commit(); conn.close()
                        st.success("添加成功")
                        st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # 5. 账号管理
    with tab5:
        st.markdown("<div class='big-card'><h4>账号管理</h4><p style='color:#64748B;'>默认初始密码223322。</p>", unsafe_allow_html=True)
        
        conn = sqlite3.connect("eval_system.db")
        df_users = pd.read_sql_query("SELECT username as 账号, password as 密码, role as 身份, school as 所属学校 FROM users WHERE role != '系统管理员'", conn)
        conn.close()
        
        if not df_users.empty:
            st.dataframe(df_users, use_container_width=True)
        
        with st.expander("新增账号"):
            with st.form("add_user"):
                new_user = st.text_input("账号")
                new_pwd = st.text_input("密码", value="223322")
                new_role = st.selectbox("身份", ["中小学教师", "教学管理者", "学生", "负责人"])
                new_school = st.text_input("所属学校")
                if st.form_submit_button("创建账号"):
                    if new_user and new_pwd and new_school:
                        conn = sqlite3.connect("eval_system.db")
                        c = conn.cursor()
                        try:
                            c.execute("INSERT INTO users (username, password, role, school) VALUES (?, ?, ?, ?)", (new_user, new_pwd, new_role, new_school))
                            conn.commit()
                            st.success(f"账号 {new_user} 创建成功！")
                        except:
                            st.error("该账号已存在！")
                        conn.close()
                        st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # 6. 导入答卷
    with tab6:
        st.markdown("<div class='big-card'><h4>导入答卷与佐证材料</h4><p style='color:#64748B;'>用于问卷星或微信小程序收集后，把导出的表格与材料导入本系统。</p>", unsafe_allow_html=True)
        st.write("1. 导入问卷星答卷 (xlsx/csv)")
        uploaded = st.file_uploader("上传 Excel", type=["xlsx", "csv"])
        if uploaded:
            st.success("文件已读取，系统将自动匹配列名。")
        st.markdown("</div>", unsafe_allow_html=True)

# ================= 普通用户答题 =================
else:
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><div class='nav-text'>中小学教学数字化转型成熟度评估系统</div><div class='nav-right'>当前身份：{st.session_state.role} ({st.session_state.school})</div></div>", unsafe_allow_html=True)
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    if st.session_state.page == "home":
        st.markdown(f"<div class='big-card'><h2 style='text-align:center;'>中小学教学数字化转型成熟度评估系统</h2><p style='text-align:center; color:#64748B;'>当前身份：{st.session_state.role} ({st.session_state.school})</p><br>", unsafe_allow_html=True)
        
        c1, c2, c3 = st.columns(3)
        if c1.button("填写正式问卷", use_container_width=True): st.session_state.page = "survey"; st.rerun()
        if c2.button("我的答卷与评估结果", use_container_width=True): st.session_state.page = "result"; st.rerun()
        
        st.markdown("</div>", unsafe_allow_html=True)
        
    elif st.session_state.page == "survey":
        conn = sqlite3.connect("eval_system.db")
        qs = pd.read_sql_query("SELECT id, dimension, title, q_type, options FROM questions WHERE role=? ORDER BY id", conn, params=(st.session_state.role,))
        conn.close()
        
        if qs.empty:
            st.warning("该身份问卷正在编制中，暂无题目。")
        else:
            with st.form("survey"):
                answers = {}
                for _, row in qs.iterrows():
                    if row['q_type'] == '量表题':
                        st.markdown(f"<div class='big-card'><b>{row['title']}</b> <span class='dim-tag'>{row['dimension']}</span>", unsafe_allow_html=True)
                        answers[row['id']] = st.radio("", ["1","2","3","4","5"], horizontal=True, label_visibility="collapsed", key=f"q_{row['id']}")
                        st.markdown("</div>", unsafe_allow_html=True)
                    else:
                        st.markdown(f"<div class='big-card'><b>{row['title']}</b>", unsafe_allow_html=True)
                        opts = row['options'].split(",") if row['options'] else []
                        if row['q_type'] == '单选题':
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
        st.markdown("### 评估结果")
        st.markdown("""
        <div class='big-card'>
            <div class='circle-score'>
                <div class='circle-inner'>
                    <div class='circle-score-num'>--</div>
                    <div style='font-size:12px; color:#64748B;'>分</div>
                </div>
            </div>
            <p style='color:#64748B; font-size:14px;'>{st.session_state.role} · 评估问卷</p>
            <h2 style='margin-top:5px;'>评估完成</h2>
            <p style='color:#475569;'>您的答卷已提交，数据已进入系统后台。</p>
        </div>
        """, unsafe_allow_html=True)
        
        st.markdown("<div class='big-card'><h4>大模型诊断分析</h4>", unsafe_allow_html=True)
        if st.button("生成 AI 专属诊断报告"):
            with st.spinner("大模型正在阅读答卷..."):
                conn = sqlite3.connect("eval_system.db")
                df_my_ans = pd.read_sql_query("SELECT q.title, a.answer FROM answers a JOIN questions q ON a.q_id=q.id WHERE a.username=?", conn, params=(st.session_state.user,))
                conn.close()
                if not df_my_ans.empty:
                    ans_text = "\n".join([f"题目：{row['title']}，回答：{row['answer']}" for _, row in df_my_ans.iterrows()])
                    prompt = f"你是一位教育数字化专家。请根据以下老师的问卷回答，给出200字左右的专业诊断与建议：\n{ans_text}"
                    try:
                        client = OpenAI(api_key=ZHIPU_API_KEY, base_url="https://open.bigmodel.cn/api/paas/v4/")
                        res = client.chat.completions.create(model="glm-4-flash", messages=[{"role": "user", "content": prompt}], temperature=0.5)
                        st.info(res.choices[0].message.content)
                    except Exception as e:
                        st.error(f"AI 接口调用失败：{e}")
                else:
                    st.warning("未找到您的答卷数据。")
        st.markdown("</div>", unsafe_allow_html=True)
        
        if st.button("返回首页"): st.session_state.page="home"; st.rerun()
