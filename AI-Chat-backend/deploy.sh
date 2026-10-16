#!/usr/bin/env bash
# =============================================================================
#  Jing AI Chat - Server Deployment Script
#  Supports Debian/Ubuntu (apt) and RHEL/CentOS/Alibaba Linux (yum/dnf)
#
#  Usage:
#    First deploy:  sudo bash deploy.sh --init
#    Update:        sudo bash deploy.sh --update
#    SSL setup:     sudo bash deploy.sh --ssl
# =============================================================================

set -euo pipefail

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
PROJECT_DIR="/opt/ai-chat-backend"
GIT_REMOTE="${GIT_REMOTE:-}"
DOMAIN_OR_IP="${DOMAIN_OR_IP:-}"
SSL_EMAIL="${SSL_EMAIL:-}"

if [ -n "${DOMAIN_OR_IP}" ] && [[ ! "${DOMAIN_OR_IP}" =~ ^[A-Za-z0-9.-]+$ ]]; then
    echo "Invalid DOMAIN_OR_IP: use only a hostname or IP address" >&2
    exit 1
fi

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'
log()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn() { echo -e "${YELLOW}[WARN]${NC}  $*"; }
err()  { echo -e "${RED}[ERR]${NC}   $*" >&2; }

# ---------------------------------------------------------------------------
# OS detection
# ---------------------------------------------------------------------------
detect_os() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        OS_ID="${ID}"
        OS_VERSION="${VERSION_ID:-}"
    elif [ -f /etc/redhat-release ]; then
        OS_ID="rhel"
    else
        OS_ID="unknown"
    fi

    # Normalize: centos/rhel/alibaba/anolis/fedora all use yum/dnf family
    case "${OS_ID}" in
        ubuntu|debian)
            PKG_MGR="apt-get"
            PKG_UPDATE="apt-get update -qq"
            PKG_INSTALL="apt-get install -y -qq"
            NGINX_CONF_DIR="/etc/nginx/sites-available"
            NGINX_ENABLED_DIR="/etc/nginx/sites-enabled"
            NETCAT_PKG="netcat-openbsd"
            DOCKER_COMPOSE_PKG="docker-compose-plugin"
            CERTBOT_PKG="certbot python3-certbot-nginx"
            ;;
        centos|rhel|alibaba|alinux|anolis|fedora|rocky|tencentos|opencloudos)
            PKG_MGR=$(command -v dnf &>/dev/null && echo "dnf" || echo "yum")
            PKG_UPDATE="${PKG_MGR} makecache -q"
            PKG_INSTALL="${PKG_MGR} install -y -q"
            NGINX_CONF_DIR="/etc/nginx/conf.d"
            NGINX_ENABLED_DIR="/etc/nginx/conf.d"
            NETCAT_PKG="nmap-ncat"
            DOCKER_COMPOSE_PKG="docker-compose-plugin"
            CERTBOT_PKG="certbot python3-certbot-nginx"
            ;;
        *)
            warn "Unknown OS: ${OS_ID}. Trying apt-get as fallback."
            PKG_MGR="apt-get"
            PKG_UPDATE="apt-get update -qq"
            PKG_INSTALL="apt-get install -y -qq"
            NGINX_CONF_DIR="/etc/nginx/conf.d"
            NGINX_ENABLED_DIR="/etc/nginx/conf.d"
            NETCAT_PKG="netcat-openbsd"
            DOCKER_COMPOSE_PKG="docker-compose-plugin"
            CERTBOT_PKG="certbot python3-certbot-nginx"
            ;;
    esac
    log "Detected OS: ${OS_ID}, package manager: ${PKG_MGR}"
}

# ---------------------------------------------------------------------------
install_deps() {
    log "Checking system dependencies..."

    detect_os

    # Docker (get.docker.com script auto-detects OS)
    if ! command -v docker &>/dev/null; then
        log "Installing Docker..."
        curl -fsSL https://get.docker.com | bash
        systemctl enable docker && systemctl start docker
    fi

    # Docker Compose plugin
    if ! docker compose version &>/dev/null; then
        log "Installing Docker Compose plugin..."
        ${PKG_UPDATE}
        ${PKG_INSTALL} ${DOCKER_COMPOSE_PKG}
    fi

    # Nginx
    if ! command -v nginx &>/dev/null; then
        log "Installing Nginx..."
        ${PKG_UPDATE}
        ${PKG_INSTALL} nginx
    fi

    # Common tools
    ${PKG_INSTALL} curl git openssl ${NETCAT_PKG}
    log "Dependencies ready"
}

# ---------------------------------------------------------------------------
ensure_env() {
    if [ ! -f .env ]; then
        warn ".env not found, creating from template..."
        POSTGRES_PASSWORD="$(openssl rand -hex 24)"
        REDIS_PASSWORD="$(openssl rand -hex 24)"
        JWT_SECRET="$(openssl rand -hex 32)"
        CREDENTIAL_SECRET="$(openssl rand -hex 32)"
        FINGERPRINT_SECRET="$(openssl rand -hex 32)"
        cat > .env <<ENVEOF
POSTGRES_DB=ai_chat
POSTGRES_USER=postgres
APP_ENV=production
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
REDIS_PASSWORD=${REDIS_PASSWORD}
DATABASE_URL=postgresql+psycopg2://postgres:${POSTGRES_PASSWORD}@postgres:5432/ai_chat
REDIS_URL=redis://:${REDIS_PASSWORD}@redis:6379/0
REDIS_MAX_CONNECTIONS=100
REDIS_ALLOW_MEMORY_FALLBACK=false
DB_POOL_SIZE=20
DB_MAX_OVERFLOW=40
DB_POOL_TIMEOUT_SECONDS=10
RATE_LIMIT_ENABLED=true
RATE_LIMIT_GLOBAL_PER_MINUTE=100
RATE_LIMIT_USER_PER_MINUTE=30
RATE_LIMIT_WS_CONNECT_PER_MINUTE=10
RATE_LIMIT_CHAT_PER_MINUTE=50
WS_HEARTBEAT_SECONDS=30
WS_MAX_CONNECTIONS_PER_USER=100
SECRET_KEY=${JWT_SECRET}
CHAT_CREDENTIAL_ENCRYPTION_KEY=${CREDENTIAL_SECRET}
CHAT_REQUEST_FINGERPRINT_KEY=${FINGERPRINT_SECRET}
LLM_CREDENTIAL_TTL_SECONDS=86400
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
ZHIPU_API_KEY=YOUR_ZHIPU_API_KEY
ZHIPU_BASE_URL=https://open.bigmodel.cn/api/paas/v4
ZHIPU_MODEL=glm-4-flash
DEEPSEEK_API_KEY=YOUR_DEEPSEEK_API_KEY
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_MODEL=deepseek-chat
DEFAULT_LLM_PROVIDER=zhipu
SMTP_HOST=smtp.qq.com
SMTP_PORT=587
SMTP_USER=YOUR_SMTP_ACCOUNT
SMTP_AUTH_CODE=YOUR_SMTP_AUTH_CODE
ENVEOF
        log ".env created. Edit API keys before re-running."
        exit 0
    fi
}

# ---------------------------------------------------------------------------
do_init() {
    log "===== First Deploy ====="
    install_deps

    mkdir -p "${PROJECT_DIR}/logs" "${PROJECT_DIR}/static/avatars" "${PROJECT_DIR}/uploads"
    cd "${PROJECT_DIR}"

    if [ -n "${GIT_REMOTE}" ]; then
        if [ -d .git ]; then
            git pull origin main
        else
            git clone "${GIT_REMOTE}" .
        fi
    else
        log "Skip git pull (GIT_REMOTE not set). Code must be uploaded via scp/rsync."
    fi

    ensure_env

    log "Building and starting containers..."
    docker compose build --no-cache
    docker compose up -d

    log "Waiting for PostgreSQL..."
    for i in $(seq 1 30); do
        if docker exec jing_postgres pg_isready -U postgres -d ai_chat &>/dev/null; then
            log "PostgreSQL ready"
            break
        fi
        sleep 2
    done

    log "Running DB migration (Alembic)..."
    docker exec jing_backend alembic upgrade head

    setup_nginx
    docker compose restart backend
    log "===== First Deploy Complete ====="
    if [ -n "${DOMAIN_OR_IP}" ]; then
        log "Backend:  http://${DOMAIN_OR_IP}/"
        log "Health:   http://${DOMAIN_OR_IP}/health"
    else
        log "Backend is listening through Nginx on this server. Set DOMAIN_OR_IP for named URLs and SSL."
    fi
}

# ---------------------------------------------------------------------------
do_update() {
    log "===== Updating ====="
    cd "${PROJECT_DIR}"

    if [ -n "${GIT_REMOTE}" ]; then
        git pull origin main
    fi

    log "Rebuilding backend..."
    docker compose up -d --no-deps --build backend
    docker image prune -f
    log "===== Update Complete ====="
}

# ---------------------------------------------------------------------------
setup_nginx() {
    if [ ! -f nginx.conf ]; then
        warn "nginx.conf not found, skip Nginx setup"
        return
    fi

    detect_os

    # RHEL/CentOS uses conf.d/, Debian uses sites-available/sites-enabled
    if [ "${NGINX_CONF_DIR}" = "/etc/nginx/conf.d" ]; then
        NGINX_TARGET="${NGINX_CONF_DIR}/jing.conf"
        cp nginx.conf "${NGINX_TARGET}"
        # Remove default server block if present
        rm -f /etc/nginx/conf.d/default.conf
    else
        NGINX_TARGET="${NGINX_CONF_DIR}/jing"
        cp nginx.conf "${NGINX_TARGET}"
        ln -sf "${NGINX_TARGET}" "${NGINX_ENABLED_DIR}/jing"
        rm -f "${NGINX_ENABLED_DIR}/default"
    fi

    if [ -n "${DOMAIN_OR_IP}" ]; then
        sed -i "s/server_name _;/server_name ${DOMAIN_OR_IP};/" "${NGINX_TARGET}"
    fi

    nginx -t && systemctl reload nginx
    log "Nginx configured"
}

# ---------------------------------------------------------------------------
do_ssl() {
    log "Setting up SSL..."
    if [ -z "${DOMAIN_OR_IP}" ] || [ -z "${SSL_EMAIL}" ]; then
        err "Set DOMAIN_OR_IP and SSL_EMAIL before running --ssl"
        exit 1
    fi
    detect_os
    if ! command -v certbot &>/dev/null; then
        ${PKG_UPDATE}
        ${PKG_INSTALL} ${CERTBOT_PKG}
    fi
    certbot --nginx --redirect -d "${DOMAIN_OR_IP}" --non-interactive --agree-tos -m "${SSL_EMAIL}"
    log "SSL configured"
}

# ---------------------------------------------------------------------------
case "${1:-}" in
    --init)   do_init ;;
    --update) do_update ;;
    --ssl)    do_ssl ;;
    *)
        echo "Usage: $0 [--init | --update | --ssl]"
        echo ""
        echo "  --init    First deploy (install Docker/Nginx, build, start all)"
        echo "  --update  Rebuild backend container only (zero-downtime)"
        echo "  --ssl     Setup Let's Encrypt SSL certificate"
        exit 1
        ;;
esac
