from urllib.parse import urljoin

import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup


COLUMNS = ["title", "company", "link"]
HEADERS = {"User-Agent": "Mozilla/5.0"}


def collect_saramin():
    response = requests.get(
        "https://www.saramin.co.kr/zf_user/search/recruit",
        params={"searchword": "데이터분석", "recruitPage": 1},
        headers=HEADERS,
        timeout=15,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.content, "html.parser")
    rows = []

    for card in soup.select(".item_recruit"):
        job = card.select_one(".job_tit a[href]")
        company = card.select_one(".corp_name")
        if job is None:
            continue

        title = (job.get("title") or job.get_text(" ", strip=True)).strip()
        href = job["href"].strip()
        if title and href:
            rows.append({
                "title": title,
                "company": company.get_text(" ", strip=True) if company else "",
                "link": urljoin(response.url, href),
            })

    return pd.DataFrame(rows, columns=COLUMNS)


def collect_jobkorea():
    response = requests.get(
        "https://www.jobkorea.co.kr/Search/",
        params={"stext": "데이터분석", "tabType": "recruit", "Page_No": 1},
        headers=HEADERS,
        timeout=15,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.content, "html.parser")
    title_selector = 'a[data-sentry-component="Title"][href*="/Recruit/GI_Read/"]'
    company_selector = (
        'a[data-sentry-element="BaseLink"][href*="/Recruit/GI_Read/"]'
        ' > span.text-typo-b2-16'
    )
    companies = {
        span.parent["href"]: span.get_text(strip=True)
        for span in soup.select(company_selector)
    }

    rows = []
    for job in soup.select(title_selector):
        title = job.get_text(" ", strip=True)
        href = job["href"].strip()
        if title and href:
            rows.append({
                "title": title,
                "company": companies.get(job["href"], ""),
                "link": urljoin(response.url, href),
            })

    return pd.DataFrame(rows, columns=COLUMNS).drop_duplicates(subset="link")


st.title("데이터분석 채용공고")

if st.button("채용공고 수집"):
    frames = []
    messages = []

    with st.spinner("사람인과 잡코리아에서 채용공고를 수집하고 있습니다."):
        for source, collect in (
            ("사람인", collect_saramin),
            ("잡코리아", collect_jobkorea),
        ):
            try:
                jobs = collect()
            except requests.RequestException as error:
                messages.append(f"{source} 수집 실패: {error}")
                continue

            if jobs.empty:
                messages.append(f"{source} 수집 결과가 0건입니다.")
            else:
                frames.append(jobs.assign(source=source))

    st.session_state["jobs"] = (
        pd.concat(frames, ignore_index=True)
        if frames
        else pd.DataFrame(columns=[*COLUMNS, "source"])
    )
    st.session_state["messages"] = messages

if "jobs" in st.session_state:
    for message in st.session_state["messages"]:
        st.warning(message)

    jobs = st.session_state["jobs"]
    if jobs.empty:
        st.info("수집된 공고가 없습니다.")
    else:
        counts = jobs.groupby("source").size().rename("공고 수")
        st.bar_chart(counts)

        keyword = st.text_input("공고 제목 키워드").strip()
        sort_by_company = st.checkbox("회사명 오름차순 정렬")

        visible = jobs
        if keyword:
            visible = visible[
                visible["title"].str.contains(keyword, case=False, regex=False)
            ]
        if sort_by_company:
            visible = visible.sort_values("company", kind="stable")

        if visible.empty:
            st.info(f"'{keyword}'에 해당하는 공고가 없습니다.")
        else:
            st.dataframe(visible[["source", "company", "title", "link"]])