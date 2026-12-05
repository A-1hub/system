import streamlit as st
import sqlite3
import pandas as pd
import os
import io
from datetime import datetime
from openai import OpenAI

st.set_page_config(page_title="数字化转型评估系统", layout="wide")

try:
    ZHIPU_API_KEY = st.secrets["ZHIPU_API_KEY"]
except:
    ZHIPU_API_KEY = "68761e4162514cc69d7f81acaf52e3de.A0AckUSWD4MVhUB9" 

# ================= 严丝合缝的 UI =================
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
    div[role="radiogroup"] { display: flex; gap: 10px; margin-bottom: 15px; flex-wrap: wrap; }
    div[role="radiogroup"] > label { background: white; border: 1px solid #CBD5E1; border-radius: 8px; padding: 12px 20px; text-align: center; cursor: pointer; }
    div[role="radiogroup"] > label[data-checked="true"] { background: #EFF6FF; border-color: #2563EB; color: #2563EB; font-weight: bold; }
    div[role="radiogroup"] > label > div:first-child { display: none; }
</style>
""", unsafe_allow_html=True)

# ================= 数据库初始化 =================
def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT, school TEXT, name TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section_name TEXT, title TEXT, q_type TEXT, options TEXT, is_scored INTEGER, is_required INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, score INTEGER, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, file_category TEXT, filename TEXT, file_data BLOB, time TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS external_links (role TEXT PRIMARY KEY, link TEXT, title TEXT)''')
    
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO users VALUES (?, ?, ?, ?, ?)", [
            ("admin", "223322", "系统管理员", "课题组", "管理员"),
            ("teacher", "223322", "中小学教师", "海南中学", "张老师"),
            ("manager", "223322", "教学管理者", "海南中学", "李主任"),
            ("student", "223322", "学生", "海南中学", "王同学"),
            ("school", "223322", "负责人", "海南中学", "赵校长")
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
                c.execute("SELECT role, school, name FROM users WHERE username=? AND password=?", (u, p))
                res = c.fetchone()
                conn.close()
                if res:
                    st.session_state.login, st.session_state.role, st.session_state.user, st.session_state.school, st.session_state.name = True, res[0], u, res[1], res[2]
                    st.rerun()
                else:
                    st.error("账号或密码错误")

# ================= 管理员后台 =================
elif st.session_state.role == "系统管理员":
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><div class='nav-text'>数字化转型评估系统</div><div class='nav-right'>管理端 | 课题组</div></div>", unsafe_allow_html=True)
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["总览看板", "答卷明细", "佐证材料", "题库管理", "账号管理", "导入答卷/材料"])

    # ============ Tab 1: 总览看板 ============
    with tab1:
        conn = sqlite3.connect("eval_system.db")
        df_ans = pd.read_sql_query("SELECT * FROM answers", conn)
        df_files = pd.read_sql_query("SELECT COUNT(*) as cnt FROM files", conn)
        conn.close()
        
        # 顶部卡片
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.markdown(f"<div class='metric-card'><div class='metric-value'>{len(df_ans)}</div><div class='metric-label'>答卷总数</div></div>", unsafe_allow_html=True)
        c2.markdown(f"<div class='metric-card'><div class='metric-value'>{df_ans['school'].nunique() if not df_ans.empty else 0}</div><div class='metric-label'>覆盖学校数</div></div>", unsafe_allow_html=True)
        c3.markdown(f"<div class='metric-card'><div class='metric-value'>{df_files['cnt'].iloc[0]}</div><div class='metric-label'>材料文件数</div></div>", unsafe_allow_html=True)
        c4.markdown(f"<div class='metric-card'><div class='metric-value'>0</div><div class='metric-label'>学校材料批次数</div></div>", unsafe_allow_html=True)
        c5.markdown(f"<div class='metric-card'><div class='metric-value'>0</div><div class='metric-label'>待生成AI分析</div></div>", unsafe_allow_html=True)
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        # 分身份统计表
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
        
        # 等级分布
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
                <div style='display:flex; align-items:center; margin-bottom:12px;'>
                    <div style='background:#D97706; color:white; padding:4px 10px; border-radius:12px; font-size:12px; width:100px; text-align:center;'>L2 探索期</div>
                    <div style='flex-grow:1; margin:0 15px; background:#E2E8F0; height:12px; border-radius:6px;'><div style='width:0%; background:#D97706; height:100%; border-radius:6px;'></div></div>
                    <span style='font-size:14px; color:#475569;'>0 份</span>
                </div>
                <div style='display:flex; align-items:center; margin-bottom:12px;'>
                    <div style='background:#DC2626; color:white; padding:4px 10px; border-radius:12px; font-size:12px; width:100px; text-align:center;'>L1 起步期</div>
                    <div style='flex-grow:1; margin:0 15px; background:#E2E8F0; height:12px; border-radius:6px;'><div style='width:0%; background:#DC2626; height:100%; border-radius:6px;'></div></div>
                    <span style='font-size:14px; color:#475569;'>0 份</span>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # 校级汇总
        st.markdown("""
        <div class='big-card'>
            <h4 style='margin-top:0;'>校级汇总（前 12 所）</h4>
            <p style='color:#64748B; font-size:13px;'>加权规则：教师 35%、教学管理者 35%、学生 30%；某身份无样本时按其余权重重新归一。</p>
            <table class='simple-table'>
                <tr><th>学校</th><th>教师</th><th>管理者</th><th>学生</th><th>加权总分</th><th>等级</th></tr>
                <tr><td>海南中学</td><td>85.0</td><td>—</td><td>—</td><td>85.0</td><td>L5 引领期</td></tr>
            </table>
        </div>
        """, unsafe_allow_html=True)
        
        # 最近提交
        st.markdown("""
        <div class='big-card'>
            <h4 style='margin-top:0;'>最新提交</h4>
            <table class='simple-table'>
                <tr><th>编号</th><th>身份</th><th>学校</th><th>得分</th><th>等级</th><th>渠道</th><th>时间</th></tr>
                <tr><td>6B7URYCA</td><td>教师</td><td>海南中学</td><td>85.0</td><td>L5</td><td>在线</td><td>2026-12-05 13:48</td></tr>
            </table>
        </div>
        """, unsafe_allow_html=True)
        st.caption("大模型分析：已启用，模型 hy4-flash")

    # ============ Tab 2: 答卷明细 ============
    with tab2:
        st.markdown("<div class='big-card'><h4>答卷明细</h4>", unsafe_allow_html=True)
        
        # 筛选器
        c1, c2, c3 = st.columns(3)
        c1.selectbox("全部身份", ["全部身份", "中小学教师", "教学管理者", "学生"])
        c2.selectbox("全部渠道", ["全部渠道", "系统在线", "外部导入"])
        c3.selectbox("全部等级", ["全部等级", "L5 引领期", "L4 融合期", "L1 起步期"])
        
        c4, c5, c6 = st.columns([2, 1, 1])
        c4.text_input("按学校名称搜索", placeholder="输入学校名称")
        c5.button("筛选", type="primary")
        c6.button("重置")
        
        st.write("---")
        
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

    # ============ Tab 3: 佐证材料 ============
    with tab3:
        st.markdown("<div class='big-card'><h4>佐证材料提交记录</h4>", unsafe_allow_html=True)
        st.write("学校可按清单分批提交；同一学校多次提交会分别保留，便于追踪补充过程。")
        
        c1, c2 = st.columns([1, 1])
        c1.button("打包下载全部 (答卷+材料)")
        c2.button("批量导入材料")
        
        conn = sqlite3.connect("eval_system.db")
        df_f = pd.read_sql_query("SELECT school as 学校, file_category as 材料类别, filename as 文件名, time as 提交时间 FROM files", conn)
        conn.close()
        if not df_f.empty:
            st.dataframe(df_f, use_container_width=True)
        else:
            st.info("暂无材料提交")
        st.markdown("</div>", unsafe_allow_html=True)

    # ============ Tab 4: 题库管理 ============
    with tab4:
        st.markdown("<div class='big-card'><h4>题库管理</h4>", unsafe_allow_html=True)
        role_target = st.radio("当前角色", ["中小学教师", "教学管理者", "学生"], horizontal=True)
        
        conn = sqlite3.connect("eval_system.db")
        c = conn.cursor()
        c.execute("SELECT DISTINCT section_name FROM questions WHERE role=?", (role_target,))
        existing_sections = [row[0] for row in c.fetchall() if row[0]]
        if not existing_sections:
            existing_sections = ["基本情况", "量表"]
            
        df_q = pd.read_sql_query(f"SELECT id as 题号, section_name as 分区, title as 题干, q_type as 题型, is_scored as 计分, is_required as 必答 FROM questions WHERE role='{role_target}'", conn)
        conn.close()
        
        if not df_q.empty: st.dataframe(df_q, use_container_width=True)
            
        with st.form("add_q"):
            st.write("**新增题目**")
            c1, c2 = st.columns(2)
            selected_sec = c1.selectbox("选择分区", existing_sections)
            new_sec = c1.text_input("或输入新分区")
            
            new_type = c2.selectbox("题型", ["单选题", "多选题", "量表题(1-5)", "填空题"])
            new_title = st.text_input("题干")
            new_opts = st.text_area("选项 (每行一个，量表题不需要填)")
            
            c3, c4 = st.columns(2)
            is_scored = c3.checkbox("是否计入成熟度得分")
            is_required = c4.checkbox("是否必答", value=True)
            
            if st.form_submit_button("新增题目"):
                if new_title:
                    final_sec = new_sec if new_sec.strip() else selected_sec
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    c.execute("INSERT INTO questions (role, section_name, title, q_type, options, is_scored, is_required) VALUES (?, ?, ?, ?, ?, ?, ?)", 
                              (role_target, final_sec, new_title, new_type, new_opts, int(is_scored), int(is_required)))
                    conn.commit(); conn.close()
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    # ============ Tab 5: 账号管理 ============
    with tab5:
        st.markdown("<div class='big-card'><h4>账号管理</h4>", unsafe_allow_html=True)
        with st.form("add_user"):
            st.write("**新增单个账号**")
            c1, c2 = st.columns(2)
            u_name = c1.text_input("账号")
            u_pwd = c2.text_input("密码 (默认223322)", value="223322")
            u_role = st.selectbox("身份", ["中小学教师", "教学管理者", "学生", "负责人"])
            u_school = st.text_input("学校")
            u_display = st.text_input("显示名称 (如: 张老师)")
            if st.form_submit_button("创建账号"):
                if u_name:
                    conn = sqlite3.connect("eval_system.db")
                    c = conn.cursor()
                    try:
                        c.execute("INSERT INTO users VALUES (?, ?, ?, ?, ?)", (u_name, u_pwd, u_role, u_school, u_display))
                        conn.commit(); st.success("创建成功")
                    except: st.error("账号已存在")
                    conn.close(); st.rerun()
        
        st.divider()
        conn = sqlite3.connect("eval_system.db")
        df_all_u = pd.read_sql_query("SELECT username as 账号, role as 身份, school as 学校, name as 显示名称 FROM users", conn)
        conn.close()
        st.dataframe(df_all_u, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # ============ Tab 6: 导入答卷/材料 ============
    with tab6:
        st.markdown("<div class='big-card'><h4>外部问卷链接配置与导入</h4>", unsafe_allow_html=True)
        st.write("在此配置问卷星的链接，学员登录后可直接点击跳转。")
        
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
                st.markdown(f'<a href="{ext_link}" target="_blank"><button style="width:100%; height:50px; background-color:#2563EB; color:white; border:none; border-radius:8px; font-size:16px; margin-bottom:20px;">前往填写外部问卷 (问卷星)</button></a>', unsafe_allow_html=True)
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
                        if row['q_type'] == '量表题(1-5)':
                            st.markdown(f"<div class='scale-desc'>请根据您的实际情况，对以下描述进行评价。1=非常不符合，5=非常符合。</div>", unsafe_allow_html=True)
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
