import streamlit as st
import os
import csv
import json
import hashlib
from datetime import datetime
from openai import OpenAI

# --- 1. 基础配置与实验设置 ---
MAX_ROUNDS = 12  # 设置最大对话轮数

def load_config():
    with open('config.json', 'r', encoding='utf-8') as f:
        return json.load(f)

config = load_config()
client = OpenAI(api_key=config['api_key'], base_url=config['base_url'])

# --- 2. 实验核心逻辑：稳定分组函数 ---
def get_group(student_id):
    """基于学号数字进行分组，1-60为对照组，61-120为实验组"""
    try:
        # 提取学生编号中的数字部分
        num_part = ''.join(filter(str.isdigit, student_id))
        if num_part:
            student_num = int(num_part)
            # 1-60为对照组，61-120为实验组
            if 1 <= student_num <= 60:
                return "Control"
            elif 61 <= student_num <= 120:
                return "Experimental"
    except:
        pass
    # 如果无法提取数字，默认使用哈希函数分组
    hash_val = int(hashlib.md5(student_id.encode()).hexdigest(), 16) % 2
    return "Experimental" if hash_val == 0 else "Control"


# --- 3. 数据保存逻辑 ---

def save_to_csv(student_id, group, role, content):

    file_exists = os.path.isfile('chat_logs.csv')

    with open('chat_logs.csv', 'a', newline='', encoding='utf-8-sig') as f:

        writer = csv.writer(f)

        if not file_exists:

            writer.writerow(['timestamp', 'student_id', 'group', 'role', 'content'])

        writer.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), student_id, group, role, content])


# --- 4. 页面设置 ---

st.set_page_config(page_title="AI 心理支持研究项目", layout="centered")


# 初始化会话状态
if "messages" not in st.session_state:
    st.session_state.messages = []
if "student_id" not in st.session_state:
    st.session_state.student_id = None
if "group" not in st.session_state:
    st.session_state.group = None
if "count" not in st.session_state:
    st.session_state.count = 0
if "admin_logged_in" not in st.session_state:
    st.session_state.admin_logged_in = False


# --- 5. 侧边栏 - 管理员入口 ---
with st.sidebar:
    st.title("管理员控制台")
    if not st.session_state.admin_logged_in:
        password = st.text_input("密码", type="password")
        if st.button("登录"):
            if password == config.get("admin_password", "admin123"):
                st.session_state.admin_logged_in = True
                st.rerun()
            else:
                st.error("密码错误")
    else:
        st.success("已登录")
        
        # 编辑系统提示词
        st.subheader("编辑系统提示词")
        exp_prompt = st.text_area(
            "实验组提示词", 
            value=config['experimental_prompt'], 
            height=300,
            key="exp_prompt"
        )
        ctrl_prompt = st.text_area(
            "对照组提示词", 
            value=config['control_prompt'], 
            height=300,
            key="ctrl_prompt"
        )
        if st.button("保存提示词"):
            config['experimental_prompt'] = exp_prompt
            config['control_prompt'] = ctrl_prompt
            with open('config.json', 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            st.success("提示词已保存")
            st.info("提示词已更新，下次对话时会生效")
        
        # 查看分组情况
        st.subheader("分组情况")
        if os.path.exists('chat_logs.csv'):
            try:
                import pandas as pd
                df = pd.read_csv('chat_logs.csv', encoding='utf-8-sig')
                if not df.empty:
                    group_info = df[['student_id', 'group']].drop_duplicates()
                    st.dataframe(group_info)
                else:
                    st.info("暂无对话记录")
            except:
                st.info("暂无对话记录")
        else:
            st.info("暂无对话记录")
        
        # 查看对话记录
        st.subheader("对话记录")
        if os.path.exists('chat_logs.csv'):
            try:
                import pandas as pd
                df = pd.read_csv('chat_logs.csv', encoding='utf-8-sig')
                if not df.empty:
                    st.dataframe(df)
                    
                    # 提供下载功能
                    # CSV格式下载
                    csv = df.to_csv(index=False, encoding='utf-8-sig')
                    st.download_button(
                        label="下载对话记录 (CSV格式)",
                        data=csv,
                        file_name="chat_logs.csv",
                        mime="text/csv"
                    )
                    
                    # TXT格式下载（按被试分组）
                    txt_content = ""
                    # 按被试编号分组
                    grouped = df.groupby('student_id')
                    for student_id, group_data in grouped:
                        txt_content += f"\n=== 被试编号：{student_id} ===\n\n"
                        # 按时间排序
                        sorted_data = group_data.sort_values('timestamp')
                        # 配对用户和AI的消息
                        i = 0
                        while i < len(sorted_data):
                            if sorted_data.iloc[i]['role'] == 'user':
                                user_content = sorted_data.iloc[i]['content']
                                ai_content = "" if i+1 >= len(sorted_data) else sorted_data.iloc[i+1]['content']
                                txt_content += f"被试询问：{user_content}\n"
                                txt_content += f"AI回答：{ai_content}\n\n"
                                i += 2
                            else:
                                i += 1
                        txt_content += "\n" + "-"*50 + "\n"
                    
                    st.download_button(
                        label="下载对话记录 (TXT格式)",
                        data=txt_content,
                        file_name="chat_logs.txt",
                        mime="text/plain"
                    )
                else:
                    st.info("暂无对话记录")
            except:
                st.info("暂无对话记录")
        else:
            st.info("暂无对话记录")
        
        # 退出按钮
        if st.button("退出"):
            st.session_state.admin_logged_in = False
            st.rerun()

# --- 6. 登录与分组界面 ---
if not st.session_state.student_id:
    st.title("欢迎参加 AI 心理支持研究")
    st.info("请先输入您的学生编号开始对话。")
    sid = st.text_input("学生编号：", placeholder="请输入老师分配给您的编号")
    if st.button("进入系统"):
        if sid:
            st.session_state.student_id = sid
            st.session_state.group = get_group(sid) # 执行稳定随机分组
            st.rerun()
        else:
            st.error("请输入编号后再继续。")
    st.stop()


# --- 6. 对话界面 ---
st.title(f"你好，AI 伙伴正在陪伴你")
# 只在管理员模式下显示组别信息
if st.session_state.admin_logged_in:
    st.caption(f"当前组别：{st.session_state.group} | 已对话轮数：{st.session_state.count}/{MAX_ROUNDS}")


# 显示历史消息

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])


# --- 7. 对话逻辑与轮数锁定 ---

if st.session_state.count < MAX_ROUNDS:

    if prompt := st.chat_input("说点什么吧..."):

        # 1. 记录并显示用户消息

        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.chat_message("user"):

            st.markdown(prompt)

        save_to_csv(st.session_state.student_id, st.session_state.group, "user", prompt)

        
        # 2. 增加轮数计数

        st.session_state.count += 1


        # 3. 获取 AI 回复

        # 根据组别选择不同的 System Prompt

        system_prompt = config['experimental_prompt'] if st.session_state.group == "Experimental" else config['control_prompt']

        
        messages = [{"role": "system", "content": system_prompt}] + [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]


        with st.chat_message("assistant"):
            with st.spinner("AI 正在回复..."):
                # 非流式传输获取结果，避免JavaScript错误
                response = client.chat.completions.create(
                    model=config['model'],
                    messages=messages,
                    stream=False,
                )
                full_response = response.choices[0].message.content
                st.markdown(full_response)

        
        # 4. 记录 AI 回复

        st.session_state.messages.append({"role": "assistant", "content": full_response})

        save_to_csv(st.session_state.student_id, st.session_state.group, "assistant", full_response)

        
        # 如果刚好达到最后一轮，立即刷新以显示结束界面

        if st.session_state.count >= MAX_ROUNDS:

            st.rerun()


else:

    # --- 8. 实验结束与引导后测 ---

    st.divider()

    st.success("🎉 今天的对话已经顺利完成！")

    
    # 替换为你实际的后测问卷链接

    # 注意：?id= 部分会自动拼接学生编号，方便数据匹配

    post_test_url = f"https://wjx.cn/vm/w9q7Zj6.aspx?sojumpindex={st.session_state.student_id}"

    
    st.markdown(f"""

        <div style="background-color: #f0f2f6; padding: 25px; border-radius: 10px; border-left: 5px solid #ff4b4b; text-align: center;">

            <h3 style="margin-top: 0;">最后一步：完成评估</h3>

            <p>感谢你的参与！请点击下方按钮完成最后的心理感受评估，这将帮助我们更好地改进 AI 系统。</p>

            <a href="{post_test_url}" target="_blank">

                <button style="background-color: #ff4b4b; color: white; border: none; padding: 12px 24px; border-radius: 5px; font-size: 16px; cursor: pointer; font-weight: bold;">

                    👉 前往后测问卷

                </button>

            </a>

            <p style="font-size: 12px; color: #666; margin-top: 15px;">完成问卷后，您的本次实验数据将被正式记录。</p>

        </div>

    """, unsafe_allow_html=True)
