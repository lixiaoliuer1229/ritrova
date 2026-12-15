"""通过 API 验证 PDF 上传、用户隔离和存储回滚。"""

import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import yaml
from fastapi.testclient import TestClient

from rag.app import create_app
from rag.conf.env_config import CONF, load_settings


PDF = b"%PDF-1.4\n%%EOF\n"
SERVER_TOKEN = "test-server-token-with-32-characters"


class UploadTest(unittest.TestCase):
    def setUp(self):
        """为每个测试启动独立应用，并使用临时目录存储数据。"""
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        env = patch.dict(os.environ, {"RITROVA_ENV": "development"})
        env.start()
        self.addCleanup(env.stop)
        self.config = self.root / "config.yaml"
        self.data_dir = self.root / ".ritrova-data"
        self.write_config("development", self.data_dir)
        self.client = TestClient(create_app(self.config))

    def write_config(self, environment, directory):
        """复用实际环境模板，将文件和数据库隔离到临时目录。"""
        template = CONF / environment / f"system-{environment}.yaml"
        data = yaml.safe_load(template.read_text(encoding="utf-8"))
        data["storage"] = {"data_dir": str(directory), "max_file_mib": 1}
        self.config.write_text(yaml.safe_dump(data), encoding="utf-8")

    def test_environment_selection(self):
        """缺省使用开发配置，测试不暴露账号，错误环境不能回退。"""
        os.environ.pop("RITROVA_ENV")
        self.assertEqual(load_settings().environment, "development")
        os.environ["RITROVA_ENV"] = "testing"
        self.assertEqual(load_settings().storage.data_dir.name, ".ritrova-test-data")
        with self.assertRaises(ValueError):
            create_app(self.config)
        self.write_config("testing", self.root / "test-data")
        self.client = TestClient(create_app(self.config))
        self.assertEqual(self.client.get("/upload-settings").json()["demo_users"], {})
        self.assertEqual(self.upload().status_code, 401)
        self.assertEqual(self.upload("ritrova-testing-only").status_code, 201)
        for invalid in ("", "prod", "../development"):
            os.environ["RITROVA_ENV"] = invalid
            with self.assertRaises(ValueError):
                load_settings()

    def upload(self, token="ritrova-local-alice", content=PDF, filename="行程.pdf"):
        """用可覆盖的密钥、内容和文件名提交测试文件。"""
        return self.client.post(
            "/documents", files={"file": (filename, content, "application/pdf")},
            headers={"Authorization": f"Bearer {token}"} if token else {},
        )

    def test_api_contract_and_frontend_origin(self):
        """检查前端的跨域请求和 OpenAPI 中的上传接口约定。"""
        self.assertEqual(self.client.get("/").status_code, 404)
        headers = {"Origin": "http://127.0.0.1:3000"}
        settings = self.client.get("/upload-settings", headers=headers)
        self.assertEqual(settings.headers["access-control-allow-origin"], headers["Origin"])
        self.assertEqual(settings.json()["demo_users"]["alice"], "ritrova-local-alice")
        preflight = self.client.options("/documents", headers={
            **headers, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization",
        })
        self.assertEqual(preflight.status_code, 200)
        self.assertIn("authorization", preflight.headers["access-control-allow-headers"].lower())
        upload = self.client.get("/openapi.json").json()["paths"]["/documents"]["post"]
        self.assertIn("multipart/form-data", upload["requestBody"]["content"])
        self.assertEqual(upload["security"], [{"HTTPBearer": []}])

    def test_same_filename_is_kept_separately_per_user(self):
        """确认同名 PDF 各自落盘，重启应用后仍有独立的记录。"""
        uploads = [self.upload(), self.upload(), self.upload("ritrova-local-bob")]
        self.assertEqual([response.status_code for response in uploads], [201, 201, 201])
        ids = {response.json()["document_id"] for response in uploads}
        self.assertEqual(len(ids), 3)
        for response, owner in zip(uploads, ("alice", "alice", "bob")):
            document = response.json()
            self.assertEqual(document["user_id"], owner)
            path = self.data_dir / "uploads" / owner / (document["document_id"] + ".pdf")
            self.assertEqual(path.read_bytes(), PDF)

        create_app(self.config)
        with closing(sqlite3.connect(self.data_dir / "ritrova.sqlite3")) as connection:
            rows = connection.execute("""
                SELECT owner_id, filename, status FROM documents
                JOIN import_jobs ON documents.id = import_jobs.document_id
                ORDER BY owner_id
            """).fetchall()
        self.assertEqual(rows, [("alice", "行程.pdf", "pending")] * 2 + [("bob", "行程.pdf", "pending")])

    def test_invalid_uploads_create_no_files(self):
        """检查上传校验返回的状态码，确认无效请求不会落盘。"""
        self.assertEqual(self.upload(None).status_code, 401)
        self.assertEqual(self.upload("wrong-key").status_code, 401)
        headers = {"Authorization": "Bearer ritrova-local-alice"}
        self.assertEqual(self.client.post("/documents", headers=headers).status_code, 400)
        self.assertEqual(self.client.post("/documents", headers=headers,
                         files=[("file", ("one.pdf", PDF)), ("file", ("two.pdf", PDF))]).status_code, 400)
        self.assertEqual(self.upload(content=b"").status_code, 400)
        self.assertEqual(self.upload(content=b"text").status_code, 415)
        self.assertEqual(self.upload(content=PDF + b" " * 1024 * 1024).status_code, 413)
        self.assertEqual(self.upload(content=PDF + b" " * 2 * 1024 * 1024).status_code, 413)
        self.assertFalse((self.data_dir / "uploads").exists())

    def test_failed_job_insert_rolls_back_upload(self):
        """模拟导入任务写入失败，检查文档记录和临时文件已清理。"""
        with closing(sqlite3.connect(self.data_dir / "ritrova.sqlite3")) as connection:
            connection.executescript("""
                CREATE TRIGGER reject_job BEFORE INSERT ON import_jobs
                BEGIN SELECT RAISE(ABORT, 'test failure'); END;
            """)
            with self.assertLogs("rag.documents.upload", level="ERROR"):
                self.assertEqual(self.upload().status_code, 500)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM documents").fetchone(), (0,))
        self.assertEqual(list((self.data_dir / "uploads" / "alice").iterdir()), [])

    def test_failed_file_publish_rolls_back_document_and_job(self):
        """模拟原件落盘失败，确认事务回滚两条记录并清理暂存文件。"""
        with patch.object(Path, "replace", side_effect=OSError("test publish failure")):
            with self.assertLogs("rag.documents.upload", level="ERROR"):
                self.assertEqual(self.upload().status_code, 500)
        with closing(sqlite3.connect(self.data_dir / "ritrova.sqlite3")) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM documents").fetchone(), (0,))
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM import_jobs").fetchone(), (0,))
        self.assertEqual(list((self.data_dir / "uploads" / "alice").iterdir()), [])

    def test_server_profile_uses_its_own_path_and_users(self):
        """检查服务器环境使用独立配置、密钥和文件目录。"""
        server_dir = self.root / "server-data"
        self.write_config("production", server_dir)
        secrets = self.root / "users.yaml"
        os.environ.update(RITROVA_ENV="production", RITROVA_USERS_FILE=str(secrets))
        with self.assertRaises(FileNotFoundError):
            create_app(self.config)
        for invalid in ({}, {"carol": "short"}, {"carol": SERVER_TOKEN, "bob": SERVER_TOKEN}):
            secrets.write_text(yaml.safe_dump(invalid), encoding="utf-8")
            with self.assertRaises(ValueError):
                create_app(self.config)
        secrets.write_text(yaml.safe_dump({"carol": SERVER_TOKEN}), encoding="utf-8")

        self.client = TestClient(create_app(self.config))
        upload_settings = self.client.get("/upload-settings")
        self.assertEqual(upload_settings.json(), {"max_file_mib": 1, "demo_users": {}})
        self.assertNotIn(SERVER_TOKEN, upload_settings.text)
        self.assertEqual(self.upload().status_code, 401)
        result = self.upload(SERVER_TOKEN, filename="../../行程.pdf")
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json()["filename"], "行程.pdf")
        saved = server_dir / "uploads" / "carol" / (result.json()["document_id"] + ".pdf")
        self.assertEqual(saved.read_bytes(), PDF)


if __name__ == "__main__":
    unittest.main()
