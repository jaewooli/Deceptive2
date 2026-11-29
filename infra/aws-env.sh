# shellcheck shell=sh
# 이 프로젝트의 AWS 자격증명(11/28): 키는 저장소 밖 리눅스 파일(권한 600)에. 쓰는 법: source infra/aws-env.sh
# ~/.aws는 Windows 폴더 링크라 권한을 못 좁혀서 이 프로젝트 프로필만 따로 둠(다른 프로필은 ~/.aws 그대로)
export AWS_CONFIG_FILE="$HOME/.config/deceptive2-aws/config"
export AWS_SHARED_CREDENTIALS_FILE="$HOME/.config/deceptive2-aws/credentials"
export AWS_PROFILE=deceptive2
export AWS_REGION=ap-northeast-2
