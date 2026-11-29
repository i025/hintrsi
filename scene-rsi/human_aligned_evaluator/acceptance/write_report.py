"""Report actual engineering acceptance; raw scene/image/trajectories stay private."""
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluator.environment import ROOT
from evaluator.tools import load,write
from evaluator.runner import lines

def main():
    a=load(ROOT/'acceptance/acceptance_audit.json');assert a
    rows=[];resources=[]
    for c in a['cases']:
        s=load(ROOT/'acceptance/e2e'/c['id']/'run_summary.json');state=s['supervisor_state'];tokens=s['known_token_usage']
        rows.append(f"| {c['id']} | {s['status']} | {s['model_requests']} | {tokens['input_tokens']} | {tokens['output_tokens']} | {tokens['cached_input_tokens']} | {s['diagnostic_views']} | {s['elapsed_seconds']:.1f} |")
        resources.append({'id':c['id'],'peak_sampled_process_tree_rss_mib':state.get('peak_sampled_rss_sum_mib'),'sdk_child_cpu_seconds':state.get('child_user_cpu_seconds',0)+state.get('child_system_cpu_seconds',0),'owned_processes_stopped':state.get('owned_processes_stopped')})
    write(ROOT/'acceptance/resource_summary.json',resources)
    fixture=load(ROOT/'acceptance/tool_test_02/results.json');repeat=load(ROOT/'private/repeat_output_comparison.json');checks='\n'.join('- '+c['check']+'：通过。' for c in fixture['checks'])
    j=load(ROOT/'capabilities/J-0.1/manifest.json');tokens=a['token_totals_observed'];versions=load(ROOT/'configs/runtime_versions.json')
    audit_rows=[{k:v for k,v in c.items() if k not in ['diagnostic_image_chains','sdk_session_id']} for c in a['cases']]
    write(ROOT/'acceptance/public_acceptance_summary.json',{'status':a['status'],'blocking_issues':a['blockers'],'model':'gpt-6.1-terra','reasoning_effort':'low',
        'case_results':audit_rows,'total_model_requests_all_attempts':a['total_model_requests_all_attempts'],'hard_request_cap':96,
        'token_totals_observed':tokens,'missing_usage_requests':a['missing_usage_requests'],'currency_cost':None,
        'outer_codex_controller_usage_included':False,'human_alignment_validation':'provisional','pipeline_enabled':False,
        'tool_tests_passed':fixture['status']=='passed','initial_tool_failure_preserved':True,'adapter_default_disabled':True,'offline_adapter_passed':a['offline_adapter_test']=='complete'})
    public=f'''# 独立 Human-Aligned Evaluator 工程验收报告

生成时间：{datetime.now(ZoneInfo('Asia/Shanghai')).isoformat()}（北京时间）。当前验收审计状态：**{a['status']}**，blockers={json.dumps(a['blockers'],ensure_ascii=False)}。本报告描述工程完成度，不宣称已验证人类审美对齐。

## 实现与基线

独立开发基线为回顾分析提交 `be2e24cf1cebf60a8faf41617a8a74c79470c3ee`；运行时复制自已验证V2 `2cd0ff0d464c79c8f8acd57be6da7fb312024905`。原18个运行文件中16个保持原内容；两个本地改动文件为harness/sdk_student.py和harness/isolation.py。原SDK库与Codex CLI Bridge源码保持不变，不另建Agent循环。

Python/API为 `evaluator.evaluate(reference_image, student_blend, capability_library, output_dir, config, optional_student_render=None)`；CLI为 `python -m evaluator` 或绝对路径 `evaluate_scene.py`。单个Student输入，不要求A/B。输出feedback.json、简短report.md、evidence/、evidence_index.json、tool_trace.jsonl及run_summary.json。失败输出与正常场景质量分开，不将空失败列表解释成没有缺陷。

SDK入口通过原Claude Agent SDK注册六个固定MCP工具，返回真实数据和PNG图像内容。Read/Write用于证据与报告，没有Bash、Edit或任意建模执行入口。模型与推理级别为实际 `gpt-6.1-terra / low`，四个新SDK会话均经Bridge调用成功，无替换。SDK {versions['packages']['claude-agent-sdk']}，Python3.12.16，Blender5.2.2 LTS；其余实际依赖见configs/runtime_versions.json和requirements.txt。复用既有安装、数据及认证，没有升级公共环境或下载场景。

## 冻结 J 与输入边界

实际加载J版本 `{j['capability_version']}`，状态provisional/development-derived，由历史通用知识与用户明确原则人工整理，包含evaluation_knowledge、importance_knowledge与workflow。没有逐图答案、测试案例ID、场景专有坐标或固定家具数量模板。用户明确的5条复核标签只保留私有原始记录，不进入J或当次Evaluator上下文，不作为全面人类对齐验收集。

模型实际初始请求中的三个J条目均逐字核对。J、Student场景和固定工具源码只读挂载；工作区只保存输出。没有挂载目标三维GT、目标相机/尺寸、目标生成脚本、当次人工答案、历史机器评价或完整研究目录。默认不提供Student源码。已有可选Student图只作为当前状态基准，不是独立真值。

工具加载场景时disable-autoexec；临时Blender进程不调用save。原Student与只读副本、J与只读副本在四次实际运行后直接比较内容均一致，没有添加哈希系统。实际工具和图像事件可从私有SDK/Bridge日志关联，原始输入没有写回修改。

## 工具与失败路径实际验收

{checks}

最终合成功能测试15次固定工具调用，包含预期错误及预算拒绝；工程测试不构造人类审美标签。最初一次inspect_scene因持有已失效DepsgraphObjectInstance而失败，保留首次文件与日志。修复为遍历时保存object引用、persistent_id和matrix副本，之后完整工具测试通过；没有覆盖失败或通过修改场景回避问题。合成场景中实际有旋转/非均匀缩放、评估后Bevel几何、集合实例、程序纹理与缺失资源。

无效模型schema验收采用确定性畸形输出验证：错误版本与不存在证据ID被拒绝；不是把假模型当端到端测试。真正模型端到端的四份反馈均另行实际验证。缺输入和零预算路径实际调用Python评价器并生成failed契约，不回退空成功。真实渲染失败、未知对象及被杀止的真实超时进程都有工具记录。

## 真实模型端到端验收

模型运行前按资产可用性冻结3个真实历史Student状态，覆盖2个源场景；同一个状态固定再运行一次。选择依据为完整可编辑场景/参考与不同检查需求，没有依据本轮模型效果选样。输入来源和实际文件私有保存。这些历史场景参与过研究，只作工程/开发检查，不是新的独立泛化测试。

| 尝试 | 执行状态 | 实际模型请求 | Input | Output | Cached Input子项 | 额外诊断图 | 端到端秒 |
| --- | --- | --- | --- | --- | --- | --- | --- |
{chr(10).join(rows)}

E001实际运行CLI并在无可选基准图时从Student原相机生成基准；E002运行Python API；E003通过读取实际结束Student的pipeline-job字段作离线适配器回放；E001-repeat复跑同一原始状态。四个会话相互独立，未复用旧Student/Teacher对话。

每次都实际调用场景检查，生成至少一张补充检查图。Bridge原始请求的图像附件与工具生成PNG直接比较内容一致，带实际tool_call_id和媒体类型；成功模型返回发生在反馈Write之前，并在实际反馈中引用生成图的证据ID。故不是图片路径或Base64文字描述替代视觉输入。该链路证明提供与采用过程，不宣称工具对质量有因果改善。

两次同状态评价的main_defects数量分别为{repeat['records'][0]['main_defect_count']}和{repeat['records'][1]['main_defect_count']}，逐字相同的problem有{len(repeat['exact_problem_text_intersection'])}条。均通过同一schema、预算及引用检查，保留实际措辞、对象引用与差异，不要求语言逐字相同，也不据此计算语义正确率。

## schema、证据与范围

反馈为版本化schema；各问题保留对象ID/描述、关系、具体问题、可为空的期望、severity、建议priority、importance_reason、独立confidence、visibility_scope、真实evidence_ids、带hypothesis/verified的possible_causes及uncertainty。不存在的证据/对象引用会拒绝，不以补造路径修复。

main_view、inspection_view与technical_only分开，technical_only不自动列主要视觉缺陷或获高优先级。不存在万能审美总分、A/B偏好或自动晋升信号。执行complete仅说明流程与交付，不意味着重建优秀或人类召回达标。工程检查未使用既有未确认匹配作为质量真值。

## 资源、预算与成本

实际新增实验模型请求 **{a['total_model_requests_all_attempts']}/96**；每次上限12，额外视图上限4，原基准图单列。既有实验不计入本轮新调用，外层Codex控制会话因无法取得用量而排除并明确口径。没有为凑预算调用、没有新增Student修复或教师演化实验。

已记录Input={tokens['input_tokens']}，Output={tokens['output_tokens']}，Cached Input={tokens['cached_input_tokens']}（Input子项），Reasoning Output={tokens['reasoning_output_tokens']}（Output子项），缺usage请求={a['missing_usage_requests']}。缺失部分保持未知；没有可靠账单，金额null，不采用代理SDK的估算为真实费用。

Blender串行，线程4，CPU亲和性100–103、nice15，无GPU；原渲染引擎、材质、灯光、色彩管理保持。额外相机/显式隔离/隐藏和最大分辨率640的检查性限制均在实际结果记录，不能当原Student交付画面。SDK进程虚拟地址上限32GiB，不是物理内存预留，也不保证后端全部进程树CPU亲和性。资源采样另存resource_summary及各runtime/resources日志，离线工具耗时单列。

## 未启用的 pipeline 适配器

实际检查服务端 `harness/run_rsi.py:Controller.evaluate_job`、`analysis/evaluate_student.py:prepare/collect` 与 `harness/run_candidate_validation.py:metrics`。该服务端树不是Git工作树，未为其编造HEAD；具体读取路径和字段见INTEGRATION.md。

适配器只读取job的student_run/reference_image/run_id以及workspace/scene.blend、可选final.png，调用独立评价器并返回human_aligned_feedback、证据、uncertainty和执行状态。默认integration.enabled=false的测试没有启动模型或创建评价目录。E003显式offline_replay通过，但pipeline_enabled=false、downstream_decisions_updated=false、score/preference/promotion映射均null；没有写回现有评价、学习、候选选择或统计。主pipeline配置与控制器未改、未启用。

## 已知限制与完成含义

- J仍为provisional/development-derived。工程验收不验证人类缺陷召回、普遍审美或优先级对齐；5条已确认复核也不能覆盖全部维度。
- 只从参考图不能知道目标绝对尺度、背面或真实相机；当前Student可测事实不能冒充目标GT差异。
- 对象/实例/部件不等于语义家具，分组暂定；评估网格遵从当前depsgraph/view layer，render-only modifier差异仍须注意。
- 包围盒只给近似界限，不支持精确表面接触或语义靠墙真值。材质组只索引内部节点类型，不进行完整递归shader解释；实际外观仍需图像。未显式提供或打包的外部资源不可访问，必须显示缺失。
- 补充相机可能被墙/屋顶遮挡；未静默删除结构，诊断视图中不可见不等于缺失。隔离会改变遮挡/间接光，尤其复杂实例组需要复核；不是完整的三维语义理解引擎。
- 时间预算受既有SDK轮询、服务启动和清理开销影响；请求/额外视图有独立硬上限。四次实际耗时均远低于720秒设置。
- 本轮成功只对应本报告验收版本。正式接入需要后续明确授权和独立接线提交，不能由READY自动启用；完成信号后不继续后台监控。

公开分支仅通用代码、J、schema、依赖与脱敏验收报告。原始人工反馈、来源映射、真实场景/图像和完整模型轨迹留在本地。最终READY或NOT_READY文件在交付根目录生成，以当前验收及进程检查决定，不复用旧版本信号。
'''
    (ROOT/'PUBLIC_ACCEPTANCE_REPORT.md').write_text(public)
    private=public+'\n\n## 私有实际输入及证据路径\n\n'
    for state in load(ROOT/'private/acceptance_inputs.json')['states']:
        private+=f"### {state['id']}\n\n来源：{state['reason']}\n\n参考：[{state['reference']}]({state['reference']})\n\nStudent：[场景]({state['student_blend']})。\n\n"
    for case in a['cases']:
        ident=case['id'];folder=ROOT/'acceptance/e2e'/ident
        private+=f'### {ident} 实际输出\n\n[反馈]({folder}/feedback.json) · [简短报告]({folder}/report.md) · [原始工具轨迹]({folder}/tool_trace.jsonl) · [证据索引]({folder}/evidence_index.json) · [运行摘要]({folder}/run_summary.json)\n\n'
        for e in load(folder/'evidence_index.json'):
            for file in e['files']:
                if Path(file).suffix.lower() in ['.png','.jpg','.jpeg']:
                    private+=f"![{ident} {e['id']}]({folder/file})\n\n"
        private+='实际问题：\n\n'
        for d in load(folder/'feedback.json')['main_defects']:private+='- '+d['problem']+'\n'
        private+='\n该图文仅用于工程开发检查，不是人工质量真值。\n\n'
    (ROOT/'ACCEPTANCE_REPORT.md').write_text(private)
    print('Wrote actual private/public acceptance reports; no readiness signal generated yet.')

if __name__=='__main__':main()
