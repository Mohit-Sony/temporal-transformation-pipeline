# Docker Setup and Database Access Guide

## Starting Docker Services

### Start All Services
```bash
# Start all infrastructure services
make start-infra

# Or use docker compose directly
docker compose -f docker/docker-compose.yml up -d
```

### Start Individual Services
```bash
# Start specific service
docker compose -f docker/docker-compose.yml up -d <service-name>

# Examples:
docker compose -f docker/docker-compose.yml up -d qdrant
docker compose -f docker/docker-compose.yml up -d app-postgresql
docker compose -f docker/docker-compose.yml up -d neo4j
```

### Stop Services
```bash
# Stop all services
make stop-infra

# Or use docker compose directly
docker compose -f docker/docker-compose.yml down
```

### Check Running Services
```bash
docker ps
```

---

## Database Access Guide

### 1. Application PostgreSQL (Port 5433)

**For application/business data storage**

#### CLI Access
```bash
docker exec -it app-postgresql psql -U appuser -d appdb
```

#### GUI Access via pgAdmin
1. Start pgAdmin:
   ```bash
   docker run -d \
     --name pgadmin \
     --network docker_temporal-network \
     -p 5050:80 \
     -e PGADMIN_DEFAULT_EMAIL=admin@admin.com \
     -e PGADMIN_DEFAULT_PASSWORD=admin \
     dpage/pgadmin4
   ```

2. Open http://localhost:5050

3. Login:
   - Email: `admin@admin.com`
   - Password: `admin`

4. Register Server:
   - Right-click "Servers" → Register → Server
   - **General tab:**
     - Name: `Application DB`
   - **Connection tab:**
     - Host: `app-postgresql`
     - Port: `5432`
     - Database: `appdb`
     - Username: `appuser`
     - Password: `appdb123`

#### Connection Details
- **Host:** localhost
- **Port:** 5433
- **Database:** appdb
- **Username:** appuser
- **Password:** appdb123

---

### 2. Neo4j Graph Database (Ports 7475/7688)

**For entity and relationship storage**

#### Web Browser Access
1. Open http://localhost:7475

2. Login:
   - **Connect URL:** `bolt://localhost:7688` (or `neo4j://localhost:7688`)
   - **Username:** `neo4j`
   - **Password:** `password123`

#### Example Queries
```cypher
// View all nodes
MATCH (n) RETURN n LIMIT 25;

// View all relationships
MATCH (a)-[r]->(b) RETURN a, r, b LIMIT 25;

// Count entities by type
MATCH (n) RETURN labels(n) as Type, count(n) as Count;
```

#### Connection Details
- **HTTP UI:** http://localhost:7475
- **Bolt Protocol:** bolt://localhost:7688
- **Username:** neo4j
- **Password:** password123

---

### 3. Qdrant Vector Database (Ports 6333/6334)

**For embeddings and RAG (Retrieval-Augmented Generation)**

#### Web Dashboard Access
1. Open http://localhost:6333/dashboard

#### API Access
```bash
# List all collections
curl http://localhost:6333/collections

# Get cluster info
curl http://localhost:6333/cluster

# Collection info (replace <collection-name>)
curl http://localhost:6333/collections/<collection-name>
```

#### Connection Details
- **Dashboard:** http://localhost:6333/dashboard
- **HTTP API:** http://localhost:6333
- **gRPC API:** localhost:6334

---

## Additional Services

### Temporal PostgreSQL (Port 5434)
**For Temporal internal data only - DO NOT use for application data**

#### CLI Access
```bash
docker exec -it temporal-postgresql psql -U temporal -d temporal
```

#### pgAdmin Access
- Host: `temporal-postgresql`
- Port: `5432`
- Database: `temporal`
- Username: `temporal`
- Password: `temporal`

---

### Temporal UI (Port 8080)
View workflow executions and history

**Access:** http://localhost:8080

---

### MinIO Console (Port 9001)
S3-compatible object storage

**Access:** http://localhost:9001
- Username: `minioadmin`
- Password: `minioadmin`

---

## Quick Reference Summary

| Service | URL | Credentials |
|---------|-----|-------------|
| **pgAdmin** | http://localhost:5050 | `admin@admin.com` / `admin` |
| **App PostgreSQL** | localhost:5433 | `appuser` / `appdb123` |
| **Neo4j Browser** | http://localhost:7475 | `neo4j` / `password123` |
| **Qdrant Dashboard** | http://localhost:6333/dashboard | (no auth) |
| **Temporal UI** | http://localhost:8080 | (no auth) |
| **MinIO Console** | http://localhost:9001 | `minioadmin` / `minioadmin` |

---

## Troubleshooting

### Port Already in Use
```bash
# Find process using port
lsof -i :<port-number>

# Stop conflicting container
docker stop <container-name>
```

### Container Won't Start
```bash
# Check logs
docker logs <container-name>

# Restart container
docker restart <container-name>
```

### Reset Database Data
```bash
# Stop services
docker compose -f docker/docker-compose.yml down

# Remove volumes (WARNING: deletes all data)
docker volume rm docker_app-postgres-data
docker volume rm docker_neo4j-data
docker volume rm docker_qdrant-data

# Restart services
docker compose -f docker/docker-compose.yml up -d
```
