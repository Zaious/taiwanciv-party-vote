"""繁中 overlay for sources.json (applied by catalog.build). Keyed by source id.

`vintage` maps the exact English vintage string a source's process() wrote to its translation; when the data is
refreshed and the English string changes, the English one is shown instead of a stale translation.
"""

LICENSES = {
    "Government Open Data License v1.0": "政府資料開放授權條款－第 1 版",
    "CC0 1.0 (public domain dedication)": "CC0 1.0（公眾領域貢獻宣告）",
    "Public domain": "公眾領域",
    "Public domain (U.S. Government-supported research data; cite Tozer et al. 2019)": "公眾領域（美國政府資助的研究資料；請引用 Tozer et al. 2019）",
    "Open Database License (ODbL) 1.0, © OpenStreetMap contributors": "開放資料庫授權條款（ODbL）1.0，© OpenStreetMap contributors",
    "Open Database License (ODbL) 1.0. © OpenStreetMap contributors": "開放資料庫授權條款（ODbL）1.0。© OpenStreetMap contributors",
    "Government Open Data License v1.0 (MOI); taiwan-atlas packaging MIT": "政府資料開放授權條款－第 1 版（內政部）；taiwan-atlas 的封裝為 MIT 授權",
    "CC BY 4.0. © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium": "CC BY 4.0。© ESA WorldCover project 2021 / 含經 ESA WorldCover consortium 處理的修改版 Copernicus Sentinel 資料（2021）",
}

ZH = {
    "caa_airports": {
        "title": "民航運輸各機場營運量－按機場分",
        "publisher": "交通部民用航空局",
        "description": "各民用機場的航空器起降架次、旅客人次（入境加出境，含過境）與貨運公噸數，提供 1952 年起的逐年資料與當年度的逐月資料（民航局民航統計，表 3）。採用最新的完整曆年與其前一年。",
        "used_for": ["機場：旅客人次、貨運量、樞紐等級"],
    },
    "cec_2026": {
        "title": "115 年地方公職人員選舉：縣市長與縣市議員各投開票所得票數",
        "publisher": "中央選舉委員會",
        "description": "2026 年 11 月 28 日地方公職人員選舉，全國 22 縣市長與 221 個縣市議員選區（含平地與山地原住民選區）、18,248 個投開票所的候選人得票數、推薦政黨、當選註記、選舉人數與投票數。",
        "used_for": ["縣市長與縣市議員選舉結果（election.json）", "鄉鎮層級六角格濾鏡與村里分裂投票分析"],
    },
    "natural_earth": {
        "title": "Natural Earth 1:50m（國家、湖泊、河流）",
        "publisher": "Natural Earth",
        "description": "地圖範圍內的鄰近海岸（中國福建，以迷霧顯示）、大型湖泊與主要河流。檔案固定於 natural-earth-vector 發行版 v5.1.2。",
        "used_for": ["境外陸地（福建沿岸）", "湖泊", "河流"],
        "vintage": {"Natural Earth v5.1.2 (1:50m)": "Natural Earth v5.1.2（1:50m）"},
    },
    "osm_tw_transport": {
        "title": "國道、快速公路、省道、鐵路、機場與港口（OpenStreetMap）",
        "publisher": "OpenStreetMap contributors，經由 Overpass API",
        "description": "OpenStreetMap 上標繪的臺灣國道（highway=motorway）、快速公路（highway=trunk）與省道（highway=primary）線條，以及鐵路（railway=rail：臺灣鐵路與高速鐵路）。另有具 IATA 代碼的機場與具名港區的中心點，僅用來標定運量數字取自民用航空局與臺灣港務公司的機場與港口位置。道路與鐵路僅作為六角格中心之間的地圖美術呈現，並非統計數字：OSM 沒有交通量資料。",
        "used_for": ["地圖上的國道、快速公路與省道", "地圖上的鐵路", "機場與商港位置"],
        "vintage": {"OpenStreetMap, 2026-11-26": "OpenStreetMap，2026-11-26"},
    },
    "ris_population": {
        "title": "各鄉鎮市區年底人口與土地面積（ODRP048）",
        "publisher": "內政部戶政司",
        "description": "368 個鄉鎮市區每年年底（2020-2025 年）的戶籍人口與土地面積。縣市合計為其所屬鄉鎮市區之和。",
        "used_for": ["城市與縣市人口", "鄉鎮市區人口與面積"],
        "vintage": {"Household registration, year-end 2020-2025 (ODRP048)": "戶籍登記，2020-2025 年底（ODRP048）"},
    },
    "srtm15": {
        "title": "SRTM15+ 全球地形模型（V2）",
        "publisher": "Scripps Institution of Oceanography；由 NOAA NMFS SWFSC ERDDAP 提供",
        "description": "地圖範圍內每個點的陸地高程與海洋深度，採 15 角秒網格（約 460 公尺）。每個六角格的地勢（平地、丘陵、山地、山峰）取自格內約 30 至 70 個陸地樣點的平均值與離散程度；海上六角格取平均水深。",
        "used_for": ["地勢（丘陵、山地、山峰）", "山體陰影", "海洋深度"],
        "vintage": {"SRTM15+ V2, 15 arc-second grid": "SRTM15+ V2，15 角秒網格"},
    },
    "tipc_ports": {
        "title": "臺灣地區國際商港貨物吞吐量",
        "publisher": "臺灣港務股份有限公司",
        "description": "七座國際商港（基隆、臺北、蘇澳、臺中、高雄、安平、花蓮）自 2001 年起的逐月貨物吞吐量（公噸），分進口、出口與國內貨物。加總最新一個十二個月齊全的曆年。工業專用港（麥寮、和平）與離島的國內港口不在此檔案內。",
        "used_for": ["港口：貨運噸數、進口、出口、國內貨物"],
    },
    "tw_boundaries": {
        "title": "縣市與鄉鎮市區界線（TopoJSON）",
        "publisher": "內政部國土測繪中心（由 taiwan-atlas 封裝）",
        "description": "22 個縣市與 368 個鄉鎮市區的輪廓，為依國土測繪中心界線檔建置的簡化 TopoJSON。用以判定每個六角格所屬的縣市與鄉鎮市區。東沙與南沙不在地圖範圍內。",
        "used_for": ["每個六角格所屬的縣市與鄉鎮市區", "縣市界線"],
        "vintage": {"taiwan-atlas 2021.9.20 (MOI boundaries)": "taiwan-atlas 2021.9.20（內政部界線）"},
    },
    "tw_rivers": {
        "title": "臺灣河川（OpenStreetMap river relations）",
        "publisher": "OpenStreetMap contributors，經由 Overpass API",
        "description": "地圖範圍內每條具名的河川 relation（waterway=river），僅取主流。主流短於 15 公里的河川不收；其餘依長度分級（第 1 級 ≥ 150 公里，如濁水溪與高屏溪），愈短則線條愈細。",
        "used_for": ["河川"],
        "vintage": {"OpenStreetMap via Overpass (retrieved with the raw file; see manifest)": "OpenStreetMap，經由 Overpass（隨原始檔擷取；見 manifest）"},
    },
    "worldcover": {
        "title": "ESA WorldCover 10 m 2021 v200",
        "publisher": "歐洲太空總署（ESA WorldCover consortium）；託管於 AWS Open Data Registry",
        "description": "10 公尺解析度的衛星地表覆蓋圖（11 類別：樹林、灌叢、草地、農地、建地、裸地、雪冰、水體、草本濕地、紅樹林、苔蘚），覆蓋地圖範圍內五個 3°×3° 圖磚。每個六角格取約 500 個隨機樣點，換算各類占比與主要地表覆蓋。",
        "used_for": ["地表覆蓋（森林、農地、草地、濕地、建地等）"],
        "vintage": {"ESA WorldCover 2021 v200 (10 m)": "ESA WorldCover 2021 v200（10 公尺）"},
    },
}
