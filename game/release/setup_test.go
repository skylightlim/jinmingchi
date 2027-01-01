package main

import (
	"archive/zip"
	"bytes"
	"crypto/sha256"
	"fmt"
	"os"
	"path/filepath"
	"testing"
)

func TestInstall(t *testing.T) {
	for _, scenario := range []string{"ok", "bad hash", "traversal", "missing exe", "existing"} {
		t.Run(scenario, func(t *testing.T) {
			dir := t.TempDir()
			tag, assets = "test", "game.zip.001,game.zip.002"
			dest := filepath.Join(dir, "JinMingChi-test")
			var b bytes.Buffer
			z := zip.NewWriter(&b)
			names := []string{"JinMingChi.exe", "JinMingChi/Content/Data/venue.json"}
			switch scenario {
			case "missing exe":
				names = names[1:]
			case "traversal":
				names = append(names, "../../escape")
			case "existing":
				if err := os.WriteFile(dest, []byte("original"), 0600); err != nil {
					t.Fatal(err)
				}
			}
			for _, name := range names {
				f, err := z.Create(name)
				if err != nil {
					t.Fatal(err)
				}
				if _, err := f.Write([]byte("fixture")); err != nil {
					t.Fatal(err)
				}
			}
			if err := z.Close(); err != nil {
				t.Fatal(err)
			}
			expected = fmt.Sprintf("%x", sha256.Sum256(b.Bytes()))
			if scenario == "bad hash" {
				expected = "wrong"
			}
			for i, part := range [][]byte{b.Bytes()[:50], b.Bytes()[50:]} {
				if err := os.WriteFile(filepath.Join(dir, fmt.Sprintf("game.zip.%03d", i+1)), part, 0600); err != nil {
					t.Fatal(err)
				}
			}
			err := install(dir)
			if scenario == "ok" {
				if err != nil {
					t.Fatal(err)
				}
				for _, name := range names {
					data, err := os.ReadFile(filepath.Join(dest, name))
					if err != nil || string(data) != "fixture" {
						t.Fatal(name, err)
					}
				}
			} else if err == nil {
				t.Fatal("unexpected success")
			}
			if scenario == "existing" {
				data, _ := os.ReadFile(dest)
				if string(data) != "original" {
					t.Fatal("overwrote existing file")
				}
			} else if scenario != "ok" {
				if _, err := os.Stat(dest); !os.IsNotExist(err) {
					t.Fatal("partial install left behind")
				}
			}
			if files, _ := filepath.Glob(filepath.Join(dir, ".jmc-*")); len(files) != 0 {
				t.Fatal("temporary files left behind")
			}
		})
	}
}
