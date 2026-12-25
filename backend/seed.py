"""可编辑的虚构示例。首次初始化后不覆盖用户数据。"""

from .db import encode, event, identifier, now
from .materials import store_document

DEMO_TEXT = '''练习提取，而不只重读

读完一个小节后，合上资料，用自己的话写出三个关键点。再打开资料检查遗漏，把错误作为下次练习的起点。

如果某个知识点在当天看起来很熟悉，可以隔一天再尝试解释。延迟后的回忆表现，能帮助区分熟悉感与可提取的理解。

重读仍然有用途。初次接触概念、检查术语或修正误解时，可以带着具体问题回到原文，随后再用练习检查理解。

当目标是解决实际问题时，试着更换题目条件，说明原方法为什么适用。只重复同一类题，可能难以暴露迁移中的漏洞。

时间不足时，可以在二十分钟内完成一次小循环。用五分钟回忆、十分钟解决一道题、五分钟记录错误与明天要检查的问题。

这些做法不一定适合所有学科或学习阶段。请先选择一个小主题试用一周，记录实际耗时、回忆表现与疲劳程度，再决定是否保留。'''


def seed(database):
    with database.transaction() as db:
        if db.execute('SELECT 1 FROM profile_revisions LIMIT 1').fetchone():
            return
        entries = [
            ('situation', '示例情境，每周工作日晚上可安排约 45 分钟学习，希望改善知识回忆和实际运用。', '仅用于演示学习方法场景'),
            ('method', '示例现行方法，先通读章节并划重点，再整理笔记，读完一章后集中做题。', '尚未经真实用户确认'),
            ('judgment', '示例判断，完整笔记让我感觉有条理，但熟悉内容可能并不代表能独立解释。', '暂定判断'),
            ('hypothesis', '示例假设，把部分重读时间改成闭卷回忆，可能帮助发现理解漏洞。', '待真实实践'),
            ('question', '示例开放问题，为什么看懂后仍然容易忘记，遇到变式题时不知道如何开始？', '首轮审阅关注点'),
        ]
        profile = {'revision': 1, 'created_at': now(), 'entries': [
            {'id': identifier(), 'category': category, 'content': content, 'scope': scope, 'is_demo': True,
             'source': '系统生成的虚构示例', 'confirmed': False, 'updated_at': now()}
            for category, content, scope in entries]}
        db.execute('INSERT INTO profile_revisions VALUES(?,?,?)', (1, encode(profile), now()))
        task_id = identifier()
        task = {'id': task_id, 'title': '让学过的内容，真正用得起来',
                'question': '如何在有限的晚间学习时间里，改善知识回忆和解题迁移？',
                'context': '这是用于熟悉工作流的示例任务。资料由系统原创编写，无外部研究背书。',
                'is_demo': True, 'created_at': now(), 'updated_at': now()}
        db.execute('INSERT INTO tasks VALUES(?,?,?,?)', (task_id, encode(task), now(), now()))
        event(db, task_id, 'task_created', title=task['title'], is_demo=True)
    store_document(database, task_id, '从重读到主动回忆 · 原创示例', [{'text': DEMO_TEXT}],
                   DEMO_TEXT.encode('utf-8'), '学习方法示例.md', '系统原创演示资料，不代表已验证结论',
                   ['示例资料仅用于演示审阅流程，内容效果待用户验证。'])
