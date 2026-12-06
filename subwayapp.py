# -*- coding: utf-8 -*-
"""
Created on Sun Dec  6 20:23:20 2026

@author: gunho
"""

import streamlit as st
import urllib.request
import xml.etree.ElementTree as ET
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
import pandas as pd
import datetime
import os

# 1. 페이지 설정 및 제목
st.set_page_config(page_title="서울지하철 승하차 분석", layout="wide")
st.title("🚇 서울지하철 승하차 인원 분석 대시보드")

# 2. 프로젝트 설명서 (강의안 7p 필수 요구사항: 제목 아래 expander)
with st.expander("📌 프로젝트 설명서 보기 (클릭해 보세요)"):
    st.markdown("""
    - **프로젝트 개요**: 서울 열린데이터광장 API를 활용하여 특정 일자의 지하철 역별/호선별 승하차 인원을 분석하는 웹 대시보드입니다.
    - **주요 기능**: 
        1. 원하는 날짜 선택 시 실시간 데이터 조회
        2. 수집된 데이터의 결측치, 중복 행 및 총승객수 통계 요약 제공
        3. 총승객수 상위 3개 역 순위 및 상위 10개 역(호선)의 승·하차 인원 시각화 차트 제공
    """)

# 3. 한글 폰트 설정 (Streamlit Cloud 리눅스 환경용 NanumGothic)
plt.rcParams["font.family"] = "NanumGothic"
plt.rcParams["axes.unicode_minus"] = False

# 4. API 인증키 불러오기 (배포 환경 st.secrets 우선, 로컬 테스트 시 .env 지원)
try:
    인증키 = st.secrets["seoulkey"]
except Exception:
    import dotenv
    dotenv.load_dotenv()
    인증키 = os.getenv("seoulkey")

# 5. 날짜 선택 위젯 (기존 input() 대체)
selected_date = st.date_input(
    "📅 분석할 사용일자를 선택하세요",
    value=datetime.date(2026, 1, 1),
    max_value=datetime.date.today()
)
use_ymd = selected_date.strftime("%Y%m%d")

# 6. 데이터 수집 및 분석 실행
if st.button("데이터 조회 및 분석 실행") or use_ymd:
    if not 인증키:
        st.error("API 인증키(seoulkey)가 설정되지 않았습니다.")
    else:
        url = f"http://openapi.seoul.go.kr:8088/{인증키}/xml/CardSubwayStatsNew/1/1000/{use_ymd}"
        try:
            with urllib.request.urlopen(url) as response:
                xml_data = response.read().decode("utf-8")
            root = ET.fromstring(xml_data)
            code_el = root.find(".//RESULT/CODE")
            msg_el = root.find(".//RESULT/MESSAGE")
            rows = root.findall(".//row")

            if (code_el is not None and code_el.text != "INFO-000") or len(rows) == 0:
                msg = msg_el.text if msg_el is not None else "데이터가 없습니다."
                st.warning(f"해당 일자의 데이터를 가져올 수 없습니다. ({msg})")
            else:
                records = []
                for row in rows:
                    records.append({
                        "USE_YMD": row.findtext("USE_YMD", default=""),
                        "SBWY_ROUT_LN_NM": row.findtext("SBWY_ROUT_LN_NM", default=""),
                        "SBWY_STNS_NM": row.findtext("SBWY_STNS_NM", default=""),
                        "GTON_TNOPE": row.findtext("GTON_TNOPE", default=""),
                        "GTOFF_TNOPE": row.findtext("GTOFF_TNOPE", default=""),
                        "REG_YMD": row.findtext("REG_YMD", default=""),
                    })
                df = pd.DataFrame(records)

                # 데이터 전처리
                df["GTON_TNOPE"] = pd.to_numeric(df["GTON_TNOPE"], errors="coerce").fillna(0)
                df["GTOFF_TNOPE"] = pd.to_numeric(df["GTOFF_TNOPE"], errors="coerce").fillna(0)
                df["총승객수"] = df["GTON_TNOPE"] + df["GTOFF_TNOPE"]

                # 화면 레이아웃 분할 (기본 정보 / 통계 요약)
                col1, col2 = st.columns(2)
                with col1:
                    st.subheader("📊 데이터 기본 정보")
                    st.write(f"- 총 수집된 역/노선 수: **{len(df):,} 개**")
                    st.write(f"- 결측치: **{int(df.isna().sum().sum())} 개**")
                    st.write(f"- 중복 행: **{int(df.duplicated().sum())} 개**")

                with col2:
                    st.subheader("📈 총승객수 통계 요약")
                    st.write(f"- 최대 총승객수: **{int(df['총승객수'].max()):,} 명**")
                    st.write(f"- 최소 총승객수: **{int(df['총승객수'].min()):,} 명**")
                    st.write(f"- 평균 총승객수: **{round(df['총승객수'].mean()):,} 명**")

                st.divider()

                # 상위 3개 역 출력
                st.subheader("🏆 역명별 총승객수 상위 3개 역")
                station_totals = (
                    df.groupby("SBWY_STNS_NM")["총승객수"].sum().sort_values(ascending=False)
                )
                cols = st.columns(3)
                for idx, (station, total) in enumerate(station_totals.head(3).items()):
                    cols[idx].metric(label=f"{idx+1}위. {station}", value=f"{int(total):,}명")

                st.divider()

                # 상위 10개 역(호선) 그래프 시각화
                st.subheader("📉 승하차 인원 상위 10개 역(호선) 차트")
                df["역명(호선명)"] = df["SBWY_STNS_NM"] + "(" + df["SBWY_ROUT_LN_NM"] + ")"
                grouped_top10 = (
                    df.groupby("역명(호선명)", as_index=False)[["GTON_TNOPE", "GTOFF_TNOPE", "총승객수"]]
                    .sum()
                    .sort_values(by="총승객수", ascending=False)
                    .head(10)
                )

                fig, ax1 = plt.subplots(figsize=(14, 7))
                x = np.arange(len(grouped_top10))

                ax1.bar(x, grouped_top10["총승객수"], width=0.8, color="steelblue", label="총승객수")
                ax1.set_ylabel("총승객수")
                ax1.yaxis.grid(True)

                ax2 = ax1.twinx()
                ax2.plot(x, grouped_top10["GTON_TNOPE"], color="darkorange", marker="o", label="승차총승객수")
                ax2.plot(x, grouped_top10["GTOFF_TNOPE"], color="forestgreen", marker="s", label="하차총승객수")
                ax2.set_ylabel("승하차승객수")
                ax2.set_ylim(0, 140000)
                ax2.set_yticks(np.arange(0, 140001, 20000))

                ax1.set_xticks(x)
                ax1.set_xticklabels(grouped_top10["역명(호선명)"], rotation=45, ha="right")

                formatted_date = f"{use_ymd[:4]}년 {use_ymd[4:6]}월 {use_ymd[6:8]}일"
                plt.title(f"[{formatted_date}] 지하철 역명 (호선명) 기준 승하차 인원 상위 10개 항목")

                handles1, labels1 = ax1.get_legend_handles_labels()
                handles2, labels2 = ax2.get_legend_handles_labels()
                ax1.legend(handles1 + handles2, labels1 + labels2, loc="upper right")

                plt.tight_layout()
                st.pyplot(fig)

        except Exception as e:
            st.error(f"데이터를 가져오는 중 문제가 발생했습니다: {e}")