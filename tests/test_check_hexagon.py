"""Tests for skills/engineering/hexagonal-architecture/scripts/check_hexagon.py.

Run: python3 -m unittest discover -s tests
"""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import textwrap
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "skills", "engineering",
                      "hexagonal-architecture", "scripts", "check_hexagon.py")
spec = importlib.util.spec_from_file_location("check_hexagon", SCRIPT)
check_hexagon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_hexagon)


class CheckHexagonTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, body):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(textwrap.dedent(body))

    def run_check(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_hexagon.main(["--root", self.root, "--json", *args])
        return code, json.loads(out.getvalue())

    def found(self, result):
        return sorted((v["file"], v["line"], v["spec"]) for v in result["violations"])

    def test_python(self):
        self.write("src/shop/app/orders.py", """\
            import os
            from decimal import Decimal
            from .ports import ForStoringOrders
            from ..adapters.sql import SqlOrders
            from shop.adapters import http
            import sqlalchemy.orm
            from . import ports
            """)
        self.write("src/shop/app/ports.py", "from typing import Protocol\n")
        code, result = self.run_check("--app", "src/shop/app", "--adapters", "src/shop/adapters",
                                      "--forbid", "sqlalchemy")
        self.assertEqual(code, 1)
        self.assertEqual(self.found(result), [
            ("src/shop/app/orders.py", 4, "..adapters.sql"),
            ("src/shop/app/orders.py", 5, "shop.adapters"),
            ("src/shop/app/orders.py", 6, "sqlalchemy.orm"),
        ])

    def test_typescript(self):
        self.write("src/app/discounter.ts", """\
            import type { ForGettingDiscountRates } from "./ports";
            import {
              PostgresRates,
            } from "../adapters/driven/postgres-rates";
            // import { x } from "../adapters/commented-out";
            /* import "../adapters/also-commented" */
            import express from "express";
            import { readFile } from "node:fs";
            import { S3Client } from "@aws-sdk/client-s3";
            import { http } from "@/adapters/driving/http";
            const lazy = () => import("../main");
            const url = "https://example.com/adapters";
            """)
        self.write("src/app/discounter.test.ts", 'import { x } from "../adapters/driven/x";\n')
        code, result = self.run_check(
            "--app", "src/app", "--adapters", "src/adapters", "--adapters", "src/main.ts",
            "--forbid", "express", "--forbid", "fs", "--forbid", "@aws-sdk",
            "--exclude", "**/*.test.ts")
        self.assertEqual(code, 1)
        self.assertEqual(self.found(result), [
            ("src/app/discounter.ts", 4, "../adapters/driven/postgres-rates"),
            ("src/app/discounter.ts", 7, "express"),
            ("src/app/discounter.ts", 8, "node:fs"),
            ("src/app/discounter.ts", 9, "@aws-sdk/client-s3"),
            ("src/app/discounter.ts", 10, "@/adapters/driving/http"),
            ("src/app/discounter.ts", 11, "../main"),
        ])

    def test_go(self):
        self.write("go.mod", "module example.com/shop\n\ngo 1.22\n")
        self.write("internal/app/app.go", """\
            package app

            import (
            \t"context"
            \tpgx "github.com/jackc/pgx/v5"
            \t"example.com/shop/internal/adapters/postgres"
            )

            import "example.com/shop/internal/app/ports"
            """)
        code, result = self.run_check("--app", "internal/app", "--adapters", "internal/adapters",
                                      "--forbid", "github.com/jackc/pgx")
        self.assertEqual(code, 1)
        self.assertEqual(self.found(result), [
            ("internal/app/app.go", 5, "github.com/jackc/pgx/v5"),
            ("internal/app/app.go", 6, "example.com/shop/internal/adapters/postgres"),
        ])

    def test_java_and_csharp(self):
        self.write("src/main/java/com/shop/app/Orders.java", """\
            package com.shop.app;
            import java.util.List;
            import com.shop.adapters.jpa.OrderEntity;
            import static org.springframework.util.Assert.notNull;
            """)
        self.write("App/Orders.cs", """\
            using System;
            using Shop.Adapters.Sql;
            using Microsoft.EntityFrameworkCore;
            """)
        code, result = self.run_check(
            "--app", "src/main/java/com/shop/app", "--app", "App",
            "--adapters", "src/main/java/com/shop/adapters", "--adapters", "Shop/Adapters",
            "--forbid", "org.springframework", "--forbid", "Microsoft.EntityFrameworkCore")
        self.assertEqual(code, 1)
        self.assertEqual(self.found(result), [
            ("App/Orders.cs", 2, "Shop.Adapters.Sql"),
            ("App/Orders.cs", 3, "Microsoft.EntityFrameworkCore"),
            ("src/main/java/com/shop/app/Orders.java", 3, "com.shop.adapters.jpa.OrderEntity"),
            ("src/main/java/com/shop/app/Orders.java", 4, "org.springframework.util.Assert.notNull"),
        ])

    def test_clean_app_passes(self):
        self.write("app/discounter.py", "from app.ports import ForGettingDiscountRates\nimport decimal\n")
        self.write("adapters/postgres.py", "import psycopg\nfrom app.ports import ForGettingDiscountRates\n")
        code, result = self.run_check("--app", "app", "--adapters", "adapters", "--forbid", "psycopg")
        self.assertEqual(code, 0)
        self.assertEqual(result, {"scanned": 1, "violations": [], "fixed_since_baseline": 0})

    def test_baseline_fails_only_on_new_violations(self):
        self.write("app/orders.py", "import sqlalchemy\nfrom adapters.sql import Orders\n")
        baseline = os.path.join(self.root, "hexagon-baseline.json")
        args = ["--app", "app", "--adapters", "adapters", "--forbid", "sqlalchemy"]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check_hexagon.main(["--root", self.root, *args, "--write-baseline", baseline]), 0)

        # Known violations, moved to other lines, still pass.
        self.write("app/orders.py", "\n\nimport sqlalchemy\nfrom adapters.sql import Orders\n")
        code, result = self.run_check(*args, "--baseline", baseline)
        self.assertEqual((code, result["violations"]), (0, []))

        # A new one fails; a fixed one is reported as progress.
        self.write("app/orders.py", "from adapters.sql import Orders\nfrom adapters.http import Client\n")
        code, result = self.run_check(*args, "--baseline", baseline)
        self.assertEqual(code, 1)
        self.assertEqual(self.found(result), [("app/orders.py", 2, "adapters.http")])
        self.assertEqual(result["fixed_since_baseline"], 1)

    def test_no_default_skip_scans_build_dirs_inside_the_app(self):
        self.write("app/build/legacy.py", "import sqlalchemy\n")
        args = ["--app", "app", "--forbid", "sqlalchemy"]
        self.assertEqual(self.run_check(*args)[1]["violations"], [])
        code, result = self.run_check(*args, "--no-default-skip")
        self.assertEqual((code, self.found(result)), (1, [("app/build/legacy.py", 1, "sqlalchemy")]))

    def test_overlapping_paths_are_rejected(self):
        self.write("src/app/x.py", "")
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                check_hexagon.main(["--root", self.root, "--app", "src", "--adapters", "src/adapters"])
        self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
