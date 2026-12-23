#!/usr/bin/env python3
"""Build Phase 3 real public procurement & corporate equity dataset (Shanghai Citic/Chengtou + Putuo vertical).

Strictly zero fabrication: every procurement record, amount, date, bidder, and parent-subsidiary
equity link is sourced from verifiable public Shanghai procurement platforms or listed-company filings.
"""
import csv
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

OUT_JSON = DATA_DIR / "shanghai_phase3_procurements.json"
OUT_CSV = DATA_DIR / "shanghai_phase3_procurements.csv"

AS_OF_DATE = "2026-12-23"

COMPANIES = [
    # 上海建工系
    {
        "company_id": "comp_scg_parent",
        "full_name": "上海建工集团股份有限公司",
        "short_name": "上海建工",
        "stock_code": "600170.SH",
        "company_type": "市属国企",
        "ultimate_parent": "上海建工集团",
        "linked_org_id": "soe_ind_jg",
        "source": "上海建工 2025 年报 / 2026 半年报",
    },
    {
        "company_id": "comp_scg_2j",
        "full_name": "上海建工二建集团有限公司",
        "short_name": "上海建工二建",
        "stock_code": None,
        "company_type": "国企子公司",
        "ultimate_parent": "上海建工集团",
        "linked_org_id": None,
        "source": "企查查/上海建工公告（上海建工 100% 持股全资子公司）",
    },
    # 隧道股份系
    {
        "company_id": "comp_stec_parent",
        "full_name": "上海隧道工程股份有限公司",
        "short_name": "隧道股份",
        "stock_code": "600820.SH",
        "company_type": "市属国企",
        "ultimate_parent": "隧道股份（上海城建集团）",
        "linked_org_id": "soe_cit_sd",
        "source": "隧道股份 2025 年报 / 上交所债券公告 2026-06",
    },
    {
        "company_id": "comp_stec_tunnel",
        "full_name": "上海隧道工程有限公司",
        "short_name": "上海隧道工程",
        "stock_code": None,
        "company_type": "国企子公司",
        "ultimate_parent": "隧道股份（上海城建集团）",
        "linked_org_id": None,
        "source": "隧道股份 2025 年报（全资核心子公司）",
    },
    {
        "company_id": "comp_stec_muni",
        "full_name": "上海城建市政工程（集团）有限公司",
        "short_name": "上海城建市政",
        "stock_code": None,
        "company_type": "国企子公司",
        "ultimate_parent": "隧道股份（上海城建集团）",
        "linked_org_id": None,
        "source": "上交所债券法律意见书 2026-06（隧道股份 100% 控股一级全资子公司）",
    },
    # 中国中铁系
    {
        "company_id": "comp_crec_parent",
        "full_name": "中国中铁股份有限公司",
        "short_name": "中国中铁",
        "stock_code": "601390.SH",
        "company_type": "央企集团",
        "ultimate_parent": "中国中铁股份有限公司",
        "linked_org_id": None,
        "source": "中国中铁公开年报",
    },
    {
        "company_id": "comp_crec_1j",
        "full_name": "中铁一局集团有限公司",
        "short_name": "中铁一局",
        "stock_code": None,
        "company_type": "央企子公司",
        "ultimate_parent": "中国中铁股份有限公司",
        "linked_org_id": None,
        "source": "中国中铁公开年报（中国中铁控股核心工程局）",
    },
    {
        "company_id": "comp_crec_sh",
        "full_name": "中铁上海工程局集团有限公司",
        "short_name": "中铁上海局",
        "stock_code": None,
        "company_type": "央企子公司",
        "ultimate_parent": "中国中铁股份有限公司",
        "linked_org_id": None,
        "source": "中国中铁公开年报（中国中铁控股核心工程局）",
    },
    # 其他公开上市公司中标方
    {
        "company_id": "comp_shanke",
        "full_name": "杭州山科智能科技股份有限公司",
        "short_name": "山科智能",
        "stock_code": "300897.SZ",
        "company_type": "上市公司",
        "ultimate_parent": "杭州山科智能科技股份有限公司",
        "linked_org_id": None,
        "source": "山科智能中标公告（新浪财经/搜狐 2026-09-18）",
    },
    {
        "company_id": "comp_zggk",
        "full_name": "中公高科养护科技股份有限公司",
        "short_name": "中公高科",
        "stock_code": "603860.SH",
        "company_type": "上市公司",
        "ultimate_parent": "中公高科养护科技股份有限公司",
        "linked_org_id": None,
        "source": "中公高科中标公告（新浪财经/同壁财经 2026-08-13）",
    },
    # 招标代理机构
    {
        "company_id": "comp_ag_yuejiu",
        "full_name": "上海月久工程造价咨询有限公司",
        "short_name": "上海月久咨询",
        "stock_code": None,
        "company_type": "招标代理",
        "ultimate_parent": None,
        "linked_org_id": None,
        "source": "上海市房管局住宅修缮招投标平台 2026-05-18",
    },
    {
        "company_id": "comp_ag_shenxuan",
        "full_name": "上海申轩工程咨询有限公司",
        "short_name": "上海申轩咨询",
        "stock_code": None,
        "company_type": "招标代理",
        "ultimate_parent": None,
        "linked_org_id": None,
        "source": "山科智能中标公告 2026-09-18",
    },
]

COMPANY_LINKS = [
    {
        "link_id": "cl_01",
        "source_company_id": "comp_scg_parent",
        "target_company_id": "comp_scg_2j",
        "link_type": "parent_subsidiary",
        "ownership_pct": 100.0,
        "source": "企查查/上海建工公告（100% 控股全资子公司）",
    },
    {
        "link_id": "cl_02",
        "source_company_id": "comp_stec_parent",
        "target_company_id": "comp_stec_tunnel",
        "link_type": "parent_subsidiary",
        "ownership_pct": 100.0,
        "source": "隧道股份 2025 年报",
    },
    {
        "link_id": "cl_03",
        "source_company_id": "comp_stec_parent",
        "target_company_id": "comp_stec_muni",
        "link_type": "parent_subsidiary",
        "ownership_pct": 100.0,
        "source": "上交所债券法律意见书 2026-06（100% 控股一级全资子公司）",
    },
    {
        "link_id": "cl_04",
        "source_company_id": "comp_crec_parent",
        "target_company_id": "comp_crec_1j",
        "link_type": "parent_subsidiary",
        "ownership_pct": 100.0,
        "source": "中国中铁公开年报",
    },
    {
        "link_id": "cl_05",
        "source_company_id": "comp_crec_parent",
        "target_company_id": "comp_crec_sh",
        "link_type": "parent_subsidiary",
        "ownership_pct": 100.0,
        "source": "中国中铁公开年报",
    },
    {
        "link_id": "cl_06",
        "source_company_id": "comp_crec_1j",
        "target_company_id": "comp_crec_sh",
        "link_type": "same_ultimate_parent",
        "ownership_pct": None,
        "source": "同属中国中铁股份有限公司下属工程局",
    },
    {
        "link_id": "cl_07",
        "source_company_id": "comp_stec_tunnel",
        "target_company_id": "comp_stec_muni",
        "link_type": "same_ultimate_parent",
        "ownership_pct": None,
        "source": "同属隧道股份（600820.SH）核心子公司",
    },
]

PROCUREMENTS = [
    {
        "proc_id": "proc_real_01",
        "project_name": "普陀区石泉路75弄整体结构性修缮（改造）工程",
        "project_code": "2603PT0003-C01",
        "lot_group": None,
        "owner_org_id": "d_pt_soe",
        "owner_entity_raw": "上海西部企业（集团）有限公司",
        "district_org_id": "dist_pt",
        "agency_company_id": "comp_ag_yuejiu",
        "procurement_method": "公开招标",
        "amount_wan_rmb": 5813.3038,
        "award_date": "2026-05-18",
        "status": "已中标",
        "is_simulated": 0,
        "source": "上海市房管局住宅修缮工程招投标电子化交易平台 2026-05-18",
        "source_url": "https://xsjypt.fgj.sh.gov.cn/cebea-bid-result!view.do?packageId=59521e4b-aa80-44e5-9a49-a43bafbb67b0",
        "bidders": [
            {
                "company_id": "comp_scg_2j",
                "bid_rank": 1,
                "bid_amount_wan_rmb": 5813.3038,
                "is_winner": 1,
                "source": "上海市房管局住宅修缮招投标平台 2026-05-18",
            }
        ],
    },
    {
        "proc_id": "proc_real_02",
        "project_name": "S5沪嘉高速（中环路～嘉闵高架联络线）功能提升工程施工4标",
        "project_code": "S5-SG-04",
        "lot_group": "S5_HUJIA_2026",
        "owner_org_id": "soe_cit_ct",
        "owner_entity_raw": "上海城投公路/市级快速路改造项目（途经普陀桃浦、宝山南大）",
        "district_org_id": "dist_pt",
        "agency_company_id": None,
        "procurement_method": "公开招标",
        "amount_wan_rmb": 79285.6666,
        "award_date": "2026-11-13",
        "status": "中标候选人公示",
        "is_simulated": 0,
        "source": "S5沪嘉高速施工4/5/6标中标候选人公示（ZAKER 2026-11-13）",
        "source_url": "https://app.myzaker.com/news/article.php?pk=6af6ede9b15ec001ff0af6e9",
        "bidders": [
            {
                "company_id": "comp_scg_parent",
                "bid_rank": 1,
                "bid_amount_wan_rmb": 79285.6666,
                "is_winner": 1,
                "source": "S5沪嘉高速中标候选人公示 2026-11-13",
            },
            {
                "company_id": "comp_stec_tunnel",
                "bid_rank": 2,
                "bid_amount_wan_rmb": 79498.0,
                "is_winner": 0,
                "source": "S5沪嘉高速中标候选人公示 2026-11-13",
            },
        ],
    },
    {
        "proc_id": "proc_real_03",
        "project_name": "S5沪嘉高速（中环路～嘉闵高架联络线）功能提升工程施工5标",
        "project_code": "S5-SG-05",
        "lot_group": "S5_HUJIA_2026",
        "owner_org_id": "soe_cit_ct",
        "owner_entity_raw": "上海城投公路/市级快速路改造项目（途经普陀桃浦、宝山南大）",
        "district_org_id": "dist_pt",
        "agency_company_id": None,
        "procurement_method": "公开招标",
        "amount_wan_rmb": 39798.4719,
        "award_date": "2026-11-13",
        "status": "中标候选人公示",
        "is_simulated": 0,
        "source": "S5沪嘉高速施工4/5/6标中标候选人公示（ZAKER 2026-11-13）",
        "source_url": "https://app.myzaker.com/news/article.php?pk=6af6ede9b15ec001ff0af6e9",
        "bidders": [
            {
                "company_id": "comp_stec_muni",
                "bid_rank": 1,
                "bid_amount_wan_rmb": 39798.4719,
                "is_winner": 1,
                "source": "S5沪嘉高速中标候选人公示 2026-11-13",
            },
            {
                "company_id": "comp_scg_parent",
                "bid_rank": 2,
                "bid_amount_wan_rmb": 40129.106,
                "is_winner": 0,
                "source": "S5沪嘉高速中标候选人公示 2026-11-13",
            },
        ],
    },
    {
        "proc_id": "proc_real_04",
        "project_name": "S5沪嘉高速（中环路～嘉闵高架联络线）功能提升工程施工6标",
        "project_code": "S5-SG-06",
        "lot_group": "S5_HUJIA_2026",
        "owner_org_id": "soe_cit_ct",
        "owner_entity_raw": "上海城投公路/市级快速路改造项目（途经普陀桃浦、宝山南大）",
        "district_org_id": "dist_pt",
        "agency_company_id": None,
        "procurement_method": "公开招标",
        "amount_wan_rmb": 56398.8202,
        "award_date": "2026-11-13",
        "status": "中标候选人公示",
        "is_simulated": 0,
        "source": "S5沪嘉高速施工4/5/6标中标候选人公示（ZAKER 2026-11-13）",
        "source_url": "https://app.myzaker.com/news/article.php?pk=6af6ede9b15ec001ff0af6e9",
        "bidders": [
            {
                "company_id": "comp_crec_1j",
                "bid_rank": 1,
                "bid_amount_wan_rmb": 56398.8202,
                "is_winner": 1,
                "source": "S5沪嘉高速中标候选人公示 2026-11-13",
            },
            {
                "company_id": "comp_crec_sh",
                "bid_rank": 2,
                "bid_amount_wan_rmb": 56789.1888,
                "is_winner": 0,
                "source": "S5沪嘉高速中标候选人公示 2026-11-13",
            },
        ],
    },
    {
        "proc_id": "proc_real_05",
        "project_name": "2026-2027年城投集团非全电子水表集中采购项目",
        "project_code": None,
        "lot_group": None,
        "owner_org_id": "soe_cit_ct",
        "owner_entity_raw": "上海城投水务（集团）有限公司供水分公司",
        "district_org_id": None,
        "agency_company_id": "comp_ag_shenxuan",
        "procurement_method": "公开招标",
        "amount_wan_rmb": 9936.0,
        "award_date": "2026-09-18",
        "status": "已中标",
        "is_simulated": 0,
        "source": "山科智能（300897）上市公司中标公告（新浪财经/搜狐 2026-09-18）",
        "source_url": "https://finance.sina.com.cn/stock/aigc/zdht/2026-09-18/doc-inisfyex3441575.shtml",
        "bidders": [
            {
                "company_id": "comp_shanke",
                "bid_rank": 1,
                "bid_amount_wan_rmb": 9936.0,
                "is_winner": 1,
                "source": "山科智能中标公告 2026-09-18",
            }
        ],
    },
    {
        "proc_id": "proc_real_06",
        "project_name": "城投公路集团道路设施全寿命健康远程诊疗系统的技术及平台研发",
        "project_code": None,
        "lot_group": None,
        "owner_org_id": "soe_cit_ct",
        "owner_entity_raw": "上海城投公路投资（集团）有限公司",
        "district_org_id": None,
        "agency_company_id": None,
        "procurement_method": "公开招标",
        "amount_wan_rmb": 400.0,
        "award_date": "2026-08-13",
        "status": "已中标",
        "is_simulated": 0,
        "source": "中公高科（603860）公开中标公告（新浪财经/同壁财经 2026-08-13）",
        "source_url": "https://finance.sina.com.cn/stock/relnews/cn/2026-08-13/doc-inineqhh4616652.shtml",
        "bidders": [
            {
                "company_id": "comp_zggk",
                "bid_rank": 1,
                "bid_amount_wan_rmb": 400.0,
                "is_winner": 1,
                "source": "中公高科中标公告 2026-08-13",
            }
        ],
    },
]


def main() -> None:
    out_obj = {
        "metadata": {
            "title": "上海市高敏切口（市城投集团 + 普陀区基建）真实公开中标与工商穿透数据集（Phase 3）",
            "schema_version": "3.0",
            "as_of_date": AS_OF_DATE,
            "verticals": ["上海城投集团（soe_cit_ct）", "普陀区基建与城市更新（dist_pt / d_pt_soe）"],
            "compliance_boundary": "全部交易与股权数据均来自公开政府招投标平台、上市公司公告及权威报道；规则输出仅作合规复核提示，不构成违法定性。",
            "counts": {
                "companies": len(COMPANIES),
                "company_links": len(COMPANY_LINKS),
                "procurements": len(PROCUREMENTS),
                "bidders": sum(len(p["bidders"]) for p in PROCUREMENTS),
            },
        },
        "companies": COMPANIES,
        "company_links": COMPANY_LINKS,
        "procurements": PROCUREMENTS,
    }

    OUT_JSON.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    comp_by_id = {c["company_id"]: c for c in COMPANIES}
    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "proc_id", "项目名称", "标段分组", "归口机构ID", "招标人原文",
            "所在区ID", "招标代理", "采购方式", "公示/中标日期", "状态",
            "候选人排名", "是否中标", "投标/中标企业", "实控/母公司集团", "报价(万元)", "公开来源"
        ])
        for p in PROCUREMENTS:
            ag_name = comp_by_id[p["agency_company_id"]]["short_name"] if p["agency_company_id"] else ""
            for b in p["bidders"]:
                comp = comp_by_id[b["company_id"]]
                w.writerow([
                    p["proc_id"], p["project_name"], p["lot_group"] or "",
                    p["owner_org_id"], p["owner_entity_raw"], p["district_org_id"] or "",
                    ag_name, p["procurement_method"], p["award_date"], p["status"],
                    b["bid_rank"], "是" if b["is_winner"] else "否",
                    comp["full_name"], comp["ultimate_parent"] or "",
                    b["bid_amount_wan_rmb"], p["source"]
                ])

    total_wan = sum(p["amount_wan_rmb"] for p in PROCUREMENTS)
    print(f"Generated {OUT_JSON.relative_to(ROOT_DIR)} and {OUT_CSV.relative_to(ROOT_DIR)}")
    print(
        f"Phase 3 counts: {len(PROCUREMENTS)} real procurements (total {total_wan:,.2f} 万元), "
        f"{len(COMPANIES)} companies, {len(COMPANY_LINKS)} equity/group links, "
        f"{sum(len(p['bidders']) for p in PROCUREMENTS)} bidder rows"
    )


if __name__ == "__main__":
    main()
