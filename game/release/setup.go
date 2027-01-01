// Portable installer for a single immutable game archive. Values supplied at link time.
package main

import (
	"archive/zip"
	"bufio"
	"crypto/sha256"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"
)

var tag, expected, assets string

func fetch(dst io.Writer, dir, name string) error {
	local, err := os.Open(filepath.Join(dir, name))
	if err == nil {
		defer local.Close()
		fmt.Println("Reading", name)
		_, err = io.Copy(dst, local)
		return err
	}
	if !os.IsNotExist(err) {
		return err
	}
	fmt.Println("Downloading", name)
	client := &http.Client{Timeout: 2 * time.Hour}
	res, err := client.Get("https://github.com/skylightlim/jinmingchi/releases/download/" + tag + "/" + name)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return fmt.Errorf("%s returned %s", name, res.Status)
	}
	_, err = io.Copy(dst, res.Body)
	return err
}

func unpack(file *zip.File, dir string) error {
	name := filepath.FromSlash(file.Name)
	if !filepath.IsLocal(name) || strings.ContainsAny(file.Name, "\\:") || !file.Mode().IsRegular() {
		return fmt.Errorf("invalid archive entry %q", file.Name)
	}
	to := filepath.Join(dir, name)
	if err := os.MkdirAll(filepath.Dir(to), 0755); err != nil {
		return err
	}
	src, err := file.Open()
	if err != nil {
		return err
	}
	defer src.Close()
	out, err := os.OpenFile(to, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0644)
	if err != nil {
		return err
	}
	_, err = io.Copy(out, src)
	closeErr := out.Close()
	if err != nil {
		return err
	}
	return closeErr
}

func install(dir string) error {
	dest := filepath.Join(dir, "JinMingChi-"+tag)
	if _, err := os.Lstat(dest); !os.IsNotExist(err) {
		return fmt.Errorf("choose a different folder, %s is already in use", dest)
	}
	tmp, err := os.MkdirTemp(dir, ".jmc-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(tmp)
	f, err := os.Create(filepath.Join(tmp, "download.zip"))
	if err != nil {
		return err
	}
	defer f.Close()
	hash := sha256.New()
	for _, name := range strings.Split(assets, ",") {
		if err = fetch(io.MultiWriter(f, hash), dir, name); err != nil {
			return err
		}
	}
	if fmt.Sprintf("%x", hash.Sum(nil)) != expected {
		return fmt.Errorf("download checksum failed. Please check any local ZIP parts and retry")
	}
	size, err := f.Seek(0, io.SeekEnd)
	if err != nil {
		return err
	}
	z, err := zip.NewReader(f, size)
	if err != nil {
		return err
	}
	fmt.Println("Download verified. Extracting the game...")
	staging := filepath.Join(tmp, "game")
	for _, file := range z.File {
		if err := unpack(file, staging); err != nil {
			return err
		}
	}
	if _, err := os.Stat(filepath.Join(staging, "JinMingChi.exe")); err != nil {
		return err
	}
	return os.Rename(staging, dest)
}

func main() {
	exe, err := os.Executable()
	if err != nil || tag == "" || assets == "" || len(expected) != 64 {
		fmt.Println("This installer has no release information.")
		os.Exit(1)
	}
	dir := filepath.Dir(exe)
	in := bufio.NewReader(os.Stdin)
	fmt.Println("Dragon Boat  |  JinMingChi", tag)
	fmt.Println("This will download the game from GitHub and unpack it beside this file.")
	fmt.Println("Allow space for the download and the game. No administrator access needed.")
	fmt.Println("Press Enter to continue or close this window to cancel.")
	if _, err = in.ReadString('\n'); err != nil {
		return
	}
	err = install(dir)
	if err != nil {
		fmt.Println("Installation failed.", err)
	} else {
		fmt.Println("Ready. Read PLAY.txt and open JinMingChi.exe in")
		fmt.Println(filepath.Join(dir, "JinMingChi-"+tag))
	}
	fmt.Println("Press Enter to close.")
	in.ReadString('\n')
	if err != nil {
		os.Exit(1)
	}
}
