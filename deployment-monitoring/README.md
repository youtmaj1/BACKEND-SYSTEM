# Scalable Backend System - Deployment & Monitoring Guide

## 📋 Overview

This guide covers the deployment and monitoring setup for the Scalable Backend System, including containerization, Kubernetes deployment, CI/CD pipeline, and observability stack.

## 🏗️ Architecture

### Components
- **API Service**: FastAPI application with auto-scaling
- **Queue Workers**: Background job processors  
- **PostgreSQL**: Primary database with replication
- **Redis**: Caching and session storage
- **Kafka**: Message queue for async processing
- **Prometheus**: Metrics collection
- **Grafana**: Dashboards and visualization
- **Jaeger**: Distributed tracing
- **Nginx**: Load balancer and reverse proxy

### Infrastructure Stack
- **Containerization**: Docker with multi-stage builds
- **Orchestration**: Kubernetes with Helm charts
- **CI/CD**: GitHub Actions with automated testing
- **Monitoring**: Prometheus + Grafana + Jaeger
- **Load Balancing**: Nginx with SSL termination

## 🚀 Quick Start

### Local Development

1. **Start services with Docker Compose:**
```bash
cd deployment-monitoring
docker-compose up -d
```

2. **Verify services:**
```bash
# API health check
curl http://localhost:8000/api/v1/health

# Grafana dashboard
open http://localhost:3000 (admin/admin123)

# Prometheus metrics
open http://localhost:9090

# Jaeger tracing
open http://localhost:16686
```

### Production Deployment

1. **Configure Kubernetes cluster:**
```bash
# Add Helm repositories
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo update

# Create namespace
kubectl create namespace production
```

2. **Deploy with Helm:**
```bash
cd deployment-monitoring/helm

# Install dependencies
helm dependency update

# Deploy to production
helm install scalable-backend . \
  --namespace production \
  --set config.environment=production \
  --set api.replicaCount=5 \
  --set worker.replicaCount=3
```

3. **Verify deployment:**
```bash
kubectl get pods -n production
kubectl get services -n production
kubectl get ingress -n production
```

## 🔧 Configuration

### Environment Variables

#### API Service
```bash
# Database
DATABASE_URL=postgresql://user:pass@host:5432/db
DATABASE_HOST=postgres
DATABASE_PORT=5432
DATABASE_NAME=scalable_backend
DATABASE_USER=postgres
DATABASE_PASSWORD=postgres123

# Redis
REDIS_URL=redis://redis:6379/0
REDIS_HOST=redis
REDIS_PORT=6379

# Kafka
KAFKA_BOOTSTRAP_SERVERS=kafka:29092

# Application
ENVIRONMENT=production
LOG_LEVEL=INFO
SECRET_KEY=your-secret-key
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Monitoring
PROMETHEUS_METRICS_PATH=/metrics
TRACING_ENABLED=true
JAEGER_ENDPOINT=http://jaeger:14268/api/traces
```

#### Worker Service
```bash
# Same as API plus:
WORKER_CONCURRENCY=4
WORKER_NAME=queue-worker-1
```

### Kubernetes Resources

#### Resource Limits
```yaml
# API pods
resources:
  limits:
    cpu: 1000m
    memory: 1Gi
  requests:
    cpu: 500m
    memory: 512Mi

# Worker pods  
resources:
  limits:
    cpu: 500m
    memory: 512Mi
  requests:
    cpu: 250m
    memory: 256Mi
```

#### Auto-scaling
```yaml
# Horizontal Pod Autoscaler
autoscaling:
  enabled: true
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilizationPercentage: 70
  targetMemoryUtilizationPercentage: 80
```

## 📊 Monitoring & Observability

### Metrics Collection

**Prometheus scrapes metrics from:**
- API service (`/metrics` endpoint)
- Queue workers (`/metrics` endpoint)
- PostgreSQL (via postgres_exporter)
- Redis (via redis_exporter)
- Kafka (via kafka_exporter)
- System metrics (via node_exporter)

### Key Metrics

#### API Metrics
- `http_requests_total` - Total HTTP requests
- `http_request_duration_seconds` - Request duration
- `http_requests_in_progress` - Active requests
- `process_cpu_seconds_total` - CPU usage
- `process_resident_memory_bytes` - Memory usage

#### Queue Metrics
- `queue_message_processing_duration_seconds` - Processing time
- `queue_messages_total` - Total messages processed
- `queue_messages_failed_total` - Failed messages
- `kafka_consumer_lag_sum` - Consumer lag

#### Database Metrics
- `pg_stat_database_numbackends` - Active connections
- `pg_stat_database_tup_returned` - Rows returned
- `pg_stat_database_tup_fetched` - Rows fetched
- `pg_database_size_bytes` - Database size

### Dashboards

**Available Grafana dashboards:**
1. **API Overview** - Request rate, error rate, response time
2. **System Resources** - CPU, memory, disk usage
3. **Database Performance** - Connections, queries, cache hits
4. **Queue Monitoring** - Message throughput, lag, processing time
5. **Error Tracking** - Error rates, failed requests, exceptions

### Alerting

**Critical alerts:**
- API service down (1 minute)
- High error rate (>5% for 2 minutes)
- Database connection failure (1 minute)
- High queue lag (>1000 messages for 5 minutes)

**Warning alerts:**
- High response time (>2s for 5 minutes)
- High CPU usage (>80% for 5 minutes)
- Low cache hit rate (<80% for 10 minutes)
- High memory usage (>90% for 5 minutes)

### Tracing

**Jaeger provides:**
- Distributed request tracing
- Performance bottleneck identification
- Service dependency mapping
- Error propagation tracking

## 🔄 CI/CD Pipeline

### GitHub Actions Workflow

**Stages:**
1. **Test & Quality** - Linting, testing, security checks
2. **Build** - Container image creation and pushing
3. **Security** - Vulnerability scanning with Trivy
4. **Deploy Staging** - Automated staging deployment
5. **Deploy Production** - Manual approval required

### Pipeline Triggers
- **Push to `main`** - Deploy to production
- **Push to `develop`** - Deploy to staging
- **Pull requests** - Run tests only
- **Manual trigger** - Deploy to specified environment

### Quality Gates
- All tests must pass (100% required)
- Code coverage > 80%
- No high/critical security vulnerabilities
- Successful container builds
- Staging deployment validation

## 🛡️ Security

### Container Security
- Non-root user execution
- Read-only root filesystem
- Minimal base images (Python slim)
- Multi-stage builds (no dev dependencies in prod)
- Regular security scanning

### Network Security
- Network policies for pod-to-pod communication
- Ingress with SSL/TLS termination
- Rate limiting on API endpoints
- Internal service mesh communication

### Secrets Management
- Kubernetes secrets for sensitive data
- External secret management (HashiCorp Vault)
- Automatic secret rotation
- Encrypted etcd storage

## 📈 Scaling

### Horizontal Scaling
- **API pods**: 2-10 replicas based on CPU/memory
- **Worker pods**: 1-5 replicas based on queue depth
- **Database**: Read replicas for read scaling
- **Cache**: Redis cluster for high availability

### Vertical Scaling
- Resource requests/limits tuning
- Memory optimization for workload patterns
- CPU allocation based on performance testing

### Auto-scaling Triggers
- CPU utilization > 70%
- Memory utilization > 80%
- Queue depth > threshold
- Response time degradation

## 🔍 Troubleshooting

### Common Issues

#### High Response Times
```bash
# Check API metrics
kubectl top pods -n production
kubectl logs -f deployment/scalable-backend-api -n production

# Review database performance
kubectl exec -it postgres-0 -n production -- psql -c "SELECT * FROM pg_stat_activity;"
```

#### Queue Processing Delays
```bash
# Check worker status
kubectl logs -f deployment/scalable-backend-worker -n production

# Kafka consumer lag
kubectl exec -it kafka-0 -n production -- kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --all-groups
```

#### Database Connection Issues
```bash
# Check database connectivity
kubectl exec -it api-pod -n production -- pg_isready -h postgres -p 5432

# Connection pool status
kubectl logs deployment/scalable-backend-api -n production | grep "database"
```

### Health Checks

#### Service Health
```bash
# API health
curl -f https://api.scalable-backend.com/api/v1/health

# Database health
kubectl exec postgres-0 -n production -- pg_isready

# Redis health
kubectl exec redis-master-0 -n production -- redis-cli ping

# Kafka health
kubectl exec kafka-0 -n production -- kafka-broker-api-versions.sh --bootstrap-server localhost:9092
```

## 📚 Additional Resources

### Documentation
- [Docker Documentation](https://docs.docker.com/)
- [Kubernetes Documentation](https://kubernetes.io/docs/)
- [Helm Documentation](https://helm.sh/docs/)
- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)

### Best Practices
- [12-Factor App Methodology](https://12factor.net/)
- [Container Security Best Practices](https://kubernetes.io/docs/concepts/security/)
- [Monitoring Best Practices](https://prometheus.io/docs/practices/)
- [GitOps Best Practices](https://www.gitops.tech/)

## 🆘 Support

### Emergency Contacts
- **On-call Engineer**: +1-XXX-XXX-XXXX
- **DevOps Team**: devops@company.com
- **Security Team**: security@company.com

### Escalation Matrix
1. **Level 1**: Development Team
2. **Level 2**: DevOps/SRE Team  
3. **Level 3**: Architecture Team
4. **Level 4**: CTO/Engineering Management
