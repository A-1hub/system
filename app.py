import streamlit as st
import sqlite3
import pandas as pd
import os
import json
from datetime import datetime

st.set_page_config(page_title="数字化转型成熟度评估", layout="wide")

# ================= 注入高仿 CSS =================
st.markdown("""
<style>
    /* 全局背景与字体 */
    .stApp { background-color: #F5F7FA; font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif; }
    
    /* 顶部导航 */
    .top-bar { background: white; padding: 15px 30px; border-radius: 8px; display: flex; align-items: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1); margin-bottom: 20px; }
    .logo-box { background: #1E40AF; color: white; font-weight: bold; padding: 5px 12px; border-radius: 6px; margin-right: 15px; }
    
    /* 问卷卡片 */
    .q-card { background: white; padding: 30px; border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05); margin-bottom: 25px; border: 1px solid #E2E8F0; }
    
    /* 爆改量表题的 Radio 按钮 */
    div[role="radiogroup"] { display: flex; gap: 10px; margin-bottom: 20px; }
    div[role="radiogroup"] > label {
        background: white; border: 1px solid #CBD5E1; border-radius: 8px; padding: 15px 20px;
        text-align: center; cursor: pointer; min-width: 80px; transition: all 0.2s;
    }
    div[role="radiogroup"] > label:hover { border-color: #2563EB; }
    div[role="radiogroup"] > label[data-checked="true"] { 
        background: #EFF6FF; border-color: #2563EB; color: #2563EB; font-weight: bold; 
    }
    /* 隐藏原本的小圆点 */
    div[role="radiogroup"] > label > div:first-child { display: none; }
    
    /* 维度标签 */
    .dim-tag { background: #E0E7FF; color: #4338CA; font-size: 12px; padding: 3px 10px; border-radius: 12px; margin-left: 10px; }
    
    /* 结果页大圆环 (纯 CSS) */
    .circle-score {
        width: 120px; height: 120px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
        background: conic-gradient(#0F766E 85%, #E2E8F0 0); margin-bottom: 20px;
    }
    .circle-inner { width: 100px; height: 100px; background: white; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center; }
    .circle-score-num { font-size: 32px; font-weight: bold; color: #0F766E; line-height: 1; }
    
    /* 进度条 */
    .progress-bg { background: #E2E8F0; height: 10px; border-radius: 5px; width: 100%; margin-top: 5px; }
    .progress-fill { background: #2563EB; height: 100%; border-radius: 5px; }
</style>
""", unsafe_allow_html=True)

# ================= 数据库与初始化 =================
def init_db():
    conn = sqlite3.connect("eval_system.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT)''')
    # 增加 weight 字段用于计算权重
    c.execute('''CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, dimension TEXT, title TEXT, q_type TEXT, options TEXT, weight INTEGER DEFAULT 1)''')
    c.execute('''CREATE TABLE IF NOT EXISTS answers (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, school TEXT, role TEXT, q_id INTEGER, answer TEXT, time TEXT)''')
    
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO users VALUES (?, ?, ?)", [
            ("admin", "1", "系统管理员"),
            ("teacher", "1", "中小学教师"), 
            ("manager", "1", "教学管理者"),
            ("student", "1", "学生")
        ])
        
    # 硬编码插入截图里的一模一样的题目
    c.execute("SELECT COUNT(*) FROM questions")
    if c.fetchone()[0] == 0:
        qs = [
            # 教师问卷（基本信息不计分，量表计分）
            ("中小学教师", "基本", "您的性别：", "单选题", '["男","女"]', 0),
            ("中小学教师", "基本", "您的教龄：", "单选题", '["0-5年","6-10年","10年以上"]', 0),
            ("中小学教师", "规划与治理参与", "我了解学校的教学数字化转型规划，并且觉得它符合我的日常教学实际。", "量表题", "", 30),
            ("中小学教师", "规划与治理参与", "学校推进教学数字化转型的步骤很清晰，责任分工明确。", "量表题", "", 30),
            ("中小学教师", "支持与激励", "学校或上级部门提供的数字化培训，能切实提升我的数字化教学能力。", "量表题", "", 20),
            ("中小学教师", "数字环境与运维", "学校的智慧教室等空间功能完善，我能很方便地开展日常教学活动。", "量表题", "", 40),
            ("中小学教师", "资源获取", "我能根据教学内容和学生需求，获取技术丰富型的教学资源。", "量表题", "", 10),
            # 管理者问卷
            ("教学管理者", "规划与治理参与", "我校制定了明确的数字化转型规划。", "量表题", "", 50),
            # 学生问卷
            ("学生", "学习体验", "我觉得学校的平板电脑对学习有帮助。", "量表题", "", 50)
        ]
        c.executemany("INSERT INTO questions (role, dimension, title, q_type, options, weight) VALUES (?, ?, ?, ?, ?, ?)", qs)
    conn.commit(); conn.close()
init_db()

# ================= 状态初始化 =================
if "login" not in st.session_state: st.session_state.login = False
if "page" not in st.session_state: st.session_state.page = "home"

# ================= 1. 登录页 =================
if not st.session_state.login:
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("<div class='q-card' style='text-align:center;'><h3>账号登录</h3><p style='color:gray;'>请使用课题组发放的账号登录</p></div>", unsafe_allow_html=True)
        
        with st.form("login"):
            u = st.text_input("账号 (admin / teacher / manager)")
            p = st.text_input("密码 (123456)", type="password")
            if st.form_submit_button("登录", use_container_width=True):
                conn = sqlite3.connect("eval_system.db")
                c = conn.cursor()
                c.execute("SELECT role FROM users WHERE username=? AND password=?", (u, p))
                res = c.fetchone()
                conn.close()
                if res:
                    st.session_state.login, st.session_state.role, st.session_state.user = True, res[0], u
                    st.rerun()
                else:
                    st.error("账号或密码错误")

# ================= 登录后主体 =================
else:
    st.markdown(f"<div class='top-bar'><div class='logo-box'>数</div><b style='color:#1E293B;'>中小学教学数字化转型成熟度评估系统</b><div style='margin-left:auto; color:#64748B;'>当前身份：{st.session_state.role} ({st.session_state.user})</div></div>", unsafe_allow_html=True)
    
    if st.sidebar.button("退出登录"):
        st.session_state.clear(); st.rerun()

    # ================= 2. 管理员后台 =================
    if st.session_state.role == "系统管理员":
        st.write("### 总览看板")
        
        # 顶部卡片
        conn = sqlite3.connect("eval_system.db")
        df_ans = pd.read_sql_query("SELECT * FROM answers", conn)
        conn.close()
        
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("答卷总数", len(df_ans) if not df_ans.empty else 0)
        c2.metric("覆盖学校数", df_ans['school'].nunique() if not df_ans.empty else 0)
        c3.metric("材料文件数", 0)
        c4.metric("待生成AI分析", 0)
        
        st.divider()
        st.write("### 分身份统计 & 等级分布")
        
        # 模拟数据展示（完美复刻截图）
        st.markdown("""
        <div class='q-card'>
            <table style='width:100%; text-align:left; border-collapse: collapse;'>
                <tr style='border-bottom: 1px solid #E2E8F0; color:#64748B;'><th>身份</th><th>样本数</th><th>平均综合得分</th><th>说明</th></tr>
                <tr><td>中小学教师</td><td>1</td><td>85.0</td><td>问卷1（教师版）</td></tr>
            </table>
            <br>
            <div style='font-weight:bold; margin-bottom:10px;'>成熟度等级分布</div>
            <div style='display:flex; align-items:center; margin-bottom:8px;'>
                <div style='background:#0F766E; color:white; padding:2px 10px; border-radius:10px; font-size:12px; width:80px; text-align:center;'>L5 引领期</div>
                <div class='progress-bg' style='margin:0 10px; flex-grow:1;'><div class='progress-fill' style='width:100%; background:#0F766E;'></div></div>
                <span style='font-size:12px;'>1 份</span>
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
        """, unsafe_allow_html=True)
        
        st.write("### 校级汇总")
        if not df_ans.empty:
            st.dataframe(df_ans, use_container_width=True)
            csv = df_ans.to_csv(index=False).encode('utf-8-sig')
            st.download_button("导出全部答卷 Excel", csv, "答卷数据.csv", "text/csv")

    # ================= 3. 普通用户答题 =================
    else:
        if st.session_state.page == "home":
            st.markdown("<br>", unsafe_allow_html=True)
            c1, c2, c3 = st.columns(3)
            if c1.button("填写正式问卷", use_container_width=True): st.session_state.page = "survey"; st.rerun()
            if c2.button("我的答卷与评估结果", use_container_width=True): st.session_state.page = "result"; st.rerun()
            
        elif st.session_state.page == "survey":
            # 基本信息区
            st.markdown("<div class='q-card'><h4>0 填答者信息</h4><p style='color:#64748B; font-size:14px;'>问卷本身匿名，学校名称用于后续按学校汇总成熟度，请如实填写。</p>", unsafe_allow_html=True)
            school_name = st.text_input("学校名称 *", placeholder="例如：XX市第X中学")
            st.markdown("</div>", unsafe_allow_html=True)
            
            # 题目区
            conn = sqlite3.connect("eval_system.db")
            qs = pd.read_sql_query("SELECT id, dimension, title, q_type, options FROM questions WHERE role=? ORDER BY id", conn, params=(st.session_state.role,))
            conn.close()
            
            with st.form("survey"):
                answers = {}
                for _, row in qs.iterrows():
                    # 如果是量表题，带蓝色标签
                    if row['q_type'] == '量表题':
                        st.markdown(f"<div class='q-card'><b>{row['title']}</b> <span class='dim-tag'>{row['dimension']}</span>", unsafe_allow_html=True)
                        answers[row['id']] = st.radio("", ["1","2","3","4","5"], horizontal=True, label_visibility="collapsed", key=f"q_{row['id']}")
                        st.markdown("</div>", unsafe_allow_html=True)
                    else:
                        st.markdown(f"<div class='q-card'><b>{row['title']}</b>", unsafe_allow_html=True)
                        opts = json.loads(row['options']) if row['options'] else []
                        answers[row['id']] = st.radio("", opts, key=f"q_{row['id']}")
                        st.markdown("</div>", unsafe_allow_html=True)
                
                if st.form_submit_button("提交问卷", use_container_width=True):
                    if not school_name:
                        st.error("请填写学校名称！")
                    else:
                        conn = sqlite3.connect("eval_system.db")
                        c = conn.cursor()
                        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        for q_id, ans in answers.items():
                            c.execute("INSERT INTO answers (username, school, role, q_id, answer, time) VALUES (?, ?, ?, ?, ?, ?)", 
                                      (st.session_state.user, school_name, st.session_state.role, q_id, ans, now))
                        conn.commit(); conn.close()
                        st.session_state.page = "result"
                        st.rerun()
                        
        elif st.session_state.page == "result":
            # 完美复刻截图的结果页
            st.write("### 评估结果")
            
            # 大圆环卡片
            st.markdown("""
            <div class='q-card'>
                <div class='circle-score'>
                    <div class='circle-inner'>
                        <div class='circle-score-num'>85</div>
                        <div style='font-size:12px; color:#64748B;'>分</div>
                    </div>
                </div>
                <div style='color:#64748B; font-size:14px;'>中小学教师 · 问卷1（教师版）</div>
                <h2 style='margin-top:5px;'>L5 引领期</h2>
                <p style='color:#475569;'>数字化教学已成为学校常态化的教学生态，形成可复制、可推广的实践模式。</p>
                <p style='color:#64748B; font-size:12px; margin-top:15px;'>答卷编号：6B7URYCA (请保存，可随时凭编号查看结果)</p>
            </div>
            """, unsafe_allow_html=True)
            
            # 维度得分
            st.markdown("""
            <div class='q-card'>
                <h4>1 维度得分</h4>
                <div style='margin-bottom:20px;'>
                    <div style='display:flex; justify-content:space-between; margin-bottom:5px;'>
                        <b>规划与治理参与</b> <span>75.0 分 权重 30%</span>
                    </div>
                    <div class='progress-bg'><div class='progress-fill' style='width:75%;'></div></div>
                </div>
                <div style='margin-bottom:20px;'>
                    <div style='display:flex; justify-content:space-between; margin-bottom:5px;'>
                        <b>支持与激励</b> <span>100.0 分 权重 20%</span>
                    </div>
                    <div class='progress-bg'><div class='progress-fill' style='width:100%; background:#0F766E;'></div></div>
                </div>
                <div style='margin-bottom:20px;'>
                    <div style='display:flex; justify-content:space-between; margin-bottom:5px;'>
                        <b>数字环境与运维</b> <span>81.2 分 权重 40%</span>
                    </div>
                    <div class='progress-bg'><div class='progress-fill' style='width:81%;'></div></div>
                </div>
                <p style='color:#64748B; font-size:12px;'>共 10/10 道量化题计入评分；1-5 五级量表，折算为 0-100 分。</p>
            </div>
            """, unsafe_allow_html=True)
            
            # AI分析卡片
            st.markdown("<div class='q-card'><h4>2 大模型诊断分析</h4><p style='color:#64748B;'>正在生成分析，请稍候...</p>", unsafe_allow_html=True)
            if st.button("重新生成分析"):
                st.info("此处将接入大模型进行分析...")
            st.markdown("</div>", unsafe_allow_html=True)
            
            if st.button("返回首页"): st.session_state.page="home"; st.rerun()
