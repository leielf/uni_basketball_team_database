import time

import requests
import pandas as pd
from bs4 import BeautifulSoup
from datetime import datetime

UNI = 'purdue'
SEASON = '2025'
BASE_URL = "https://www.sports-reference.com/"
ALL_GAMES_URL = f"{BASE_URL}/cbb/schools/{UNI}/men/{SEASON}-schedule.html"
ROSTER_STATS_URL = f"{BASE_URL}/cbb/schools/{UNI}/men/{SEASON}.html"


def get_trs_from_table(url, tid):
    res = requests.get(url)
    soup = BeautifulSoup(res.text, 'html.parser')
    table = soup.find('table', attrs={'id': tid})
    trs = table.find_all('tr')
    return trs

def convert_to_inches(height_str):
    f, inc = height_str.split('-')
    return int(f)*12 + int(inc)

def add_position(pos):
    if pos == 'F':
        return 'Forward'
    if pos == 'C':
        return 'Center'
    return 'Guard'

def parse_value(val):
    val = val.strip()
    if val == '' or val is None:
        return 0
    try:
        return int(val)
    except ValueError:
        try:
            return float(val)
        except ValueError:
            return val

def get_all_games():
    trs = get_trs_from_table(ALL_GAMES_URL, 'schedule')
    columns = [th.text.strip() for th in trs[0].find_all('th')]
    columns[0] = 'GameID'
    # some columns do not have a name, so i used a data_stats attribute value
    columns[4] = 'Location'
    columns[8] = 'Result'
    game_url_dict = {}
    rows = []
    #process table rows:
    for i in range(1, len(trs)):
        # there are some rows that are not game entries in this table
        if trs[i].attrs and trs[i]['class'][0] == 'thead':
            continue
        values = []
        # add id
        th = trs[i].find_all('th')
        gid = int(th[0].text.strip())
        values.append(gid)
        # add other values
        tds = trs[i].find_all('td')
        # save urls for each games to access its info later
        game_url = f"{BASE_URL}{tds[0].find('a')['href']}"
        game_url_dict[gid] = game_url
        # extracting data for each game
        game_date = datetime.strptime(tds[0].text.strip(), "%a, %b %d, %Y").strftime("%m/%d/%Y")
        values.append(game_date)
        game_time = datetime.strptime(f"{tds[1].text.strip()}m", "%I:%M%p").strftime("%I:%M%p")
        values.append(game_time)
        for j in range(2, 15):
            values.append(tds[j].text.strip())
        # remove opponent's AP ranking
        values[5] = values[5].split("\xa0")[0].strip()
        # change empty value in Location column to H:
        if not values[4]:
            values[4] = 'H'
        rows.append(values)
    all_games_df = pd.DataFrame(rows, columns=columns)
    # removing OT column to the table
    all_games_df = all_games_df.drop('OT', axis=1)
    all_games_df.to_csv(f"{UNI}_games_schedule.csv", index=False)
    return game_url_dict


def get_roster():
    trs = get_trs_from_table(ROSTER_STATS_URL, 'roster')
    roster_col_names = [th.text.strip() for th in trs[0].find_all('th')]
    roster_col_names.pop(len(roster_col_names)-1)
    # roster_col_names.append('PlayerID')
    rows = []
    # player_id_dict = {}
    for i in range(1, len(trs)):
        values = []
        th = trs[i].find_all('th')
        # add name
        name = th[0].text.strip()
        values.append(name)
        tds = trs[i].find_all('td')
        # add number
        values.append(int(tds[0].text.strip()))
        # add class, position
        values.append(tds[1].text.strip())
        values.append(tds[2].text.strip())
        # add height
        height = convert_to_inches(tds[3].text.strip())
        values.append(height)
        # add weight
        values.append(int(tds[4].text.strip()))
        # add hometown, high school, RSCI top 100, i'm not adding summary
        for j in range(5, 8):
            values.append(tds[j].text.strip())
        # add id
        # values.append(i)
        # player_id_dict[i] = name
        rows.append(values)
    roster_df = pd.DataFrame(rows, columns=roster_col_names)
    roster_df.to_csv(f"{UNI}_roster.csv", index=False)

def get_one_game_headers(game_url):
    res = requests.get(game_url)
    soup = BeautifulSoup(res.text, 'html.parser')
    players_table = soup.find('table', attrs={'id': 'box-score-basic-purdue'})
    trs = players_table.find_all('tr')
    headers = [th.text.strip() for th in trs[1].find_all('th')]
    headers[0] = 'Player'
    headers.append('GameID')
    return headers


def all_games_stats(game_url_dict):
    rows = []
    headers = get_one_game_headers(game_url_dict[1])
    for gid in game_url_dict.keys():
        print('----------------------\nAdding player stats from game', gid)
        one_game_rows = get_one_game_stats(game_url_dict[gid], gid)
        for r in one_game_rows:
            rows.append(r)
        print('Finished, sleeping for 4 sec')
        time.sleep(4)
    df = pd.DataFrame(rows, columns=headers)
    df.to_csv(f'{UNI}_players_stats_all_games.csv', index=False)


def get_one_game_stats(game_url, gid):
    trs = get_trs_from_table(game_url, 'box-score-basic-purdue')
    rows = []
    for i in range(2, len(trs)-1):
        values = []
        th = trs[i].find_all('th')
        if trs[i].attrs and trs[i]['class'][0] == 'thead':
            continue
        # add name
        name = th[0].text.strip()
        values.append(name)
        tds = trs[i].find_all('td')
        for td in tds:
            val = td.text.strip()
            values.append(parse_value(val))
        values.append(gid)
        rows.append(values)
    return rows


def get_total_per_game_stats(tid):
    trs = get_trs_from_table(ROSTER_STATS_URL, tid)
    col_names = [th.text.strip() for th in trs[0].find_all('th')]
    # removing column 'rank', we can just sort it later
    col_names.pop(0)
    # removing awards column
    col_names.pop(len(col_names)-1)
    rows = []
    for i in range(1, len(trs) - 1):
        values = []
        tds = trs[i].find_all('td')
        # add name
        values.append(tds[0].text.strip())
        # add position
        values.append(tds[1].text.strip())
        # add numerical values
        for td in tds[2:(len(tds)-1)]:
            val = td.text.strip()
            values.append(parse_value(val))
        # add awards columns
        # values.append(tds[len(tds)-1].text.strip())
        rows.append(values)
    df = pd.DataFrame(rows, columns=col_names)
    df.to_csv(f"{UNI}_{tid}.csv", index=False)



get_total_per_game_stats('players_totals')
time.sleep(5)
get_total_per_game_stats('players_per_game')
time.sleep(5)

game_url_dict = get_all_games()
time.sleep(5)
# all_games_stats(game_url_dict)

get_roster()
time.sleep(5)





