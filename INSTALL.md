# 시뮬레이터 보유자를 위한 실행 안내

## 필요한 것

- 이 서버의 API와 호환되는 **Tank Challenge 2.0 시뮬레이터**
- Python 3.12 환경과 아래 의존성
- 이 저장소의 코드·YOLO 가중치·사격표·지형 데이터·맵 파일

시뮬레이터 제공 및 이용 조건은 방배동 벨리에서 안내합니다. [Tank Challenge 공식 안내](https://tc.bvdev.co.kr/docs/start/overview)

## 1. 파일과 Python 환경 준비

Git으로 복제하거나 GitHub의 **Code → Download ZIP**으로 내려받습니다. 학습된 `models/mustbest.pt`도 함께 포함됩니다.

```bash
git clone https://github.com/TS-thecreator/Occluded-Tank-Detection-AutoFire-Navigation.git
cd Occluded-Tank-Detection-AutoFire-Navigation
python -m venv .venv
```

가상환경을 활성화합니다.

- Linux/macOS: `source .venv/bin/activate`
- Windows PowerShell: `.venv\Scripts\Activate.ps1`

아래는 CPU 실행을 위한 설치 명령입니다.

```bash
python -m pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
```

## 2. 시뮬레이터와 실행 설정 맞추기

`config/demo.json`에는 시작점, 경로 목표, 최종 목적지, 사격 경유지, 카메라와 조준 보정값이 있습니다. 실제 시뮬레이터의 지형·시작 위치와 설정이 맞아야 합니다.

- `data/map.csv`: 경로 탐색에 사용하는 지형 고도 데이터
- `data/firedata.csv`: 거리에 따른 포신각을 조회하는 사격표
- `simulator_maps/Map1.map`, `Map2.map`: 시뮬레이터 맵 파일

맵 파일은 서버 실행만으로 시뮬레이터에 자동 적용되지 않습니다. 기본 설정은 경유지 21개를 생성하고 네 번째 경유지에서 사격하도록 되어 있습니다.

## 3. 서버 시작 및 연결

```bash
python run.py
```

기본적으로 `0.0.0.0:5000`에서 요청을 받습니다. 시뮬레이터에서 접근할 서버 주소를 연결하고, 이미지·위치·포탑 각도·명중 결과가 전달되도록 해야 합니다. 요청 경로와 데이터 형식은 [API 문서](docs/API.md)에 있습니다.

설정 파일을 별도로 만든 경우 다음처럼 지정합니다. 데이터·모델 경로는 설정 JSON 파일의 위치를 기준으로 해석합니다.

```bash
python run.py --config config/my-map.json
```
