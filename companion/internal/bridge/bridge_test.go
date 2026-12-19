package bridge

import (
	"context"
	"encoding/json"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestReadOnlyProxy(t *testing.T) {
	hits := 0
	backend := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		hits++
		if r.Header.Get("Authorization") != "" || r.Header.Get("X-Forwarded-For") != "" {
			t.Error("forwarded credentials")
		}
		if r.URL.RawQuery != "id=1&id=2" {
			t.Error("query changed")
		}
		w.Write([]byte("book-data"))
	}))
	defer backend.Close()
	u, _ := url.Parse(backend.URL)
	proxy := httptest.NewServer(ReadOnlyProxy(u))
	defer proxy.Close()
	for _, method := range []string{"POST", "PUT", "DELETE", "PATCH", "CONNECT"} {
		req, _ := http.NewRequest(method, proxy.URL+"/", nil)
		r, e := http.DefaultClient.Do(req)
		if e != nil {
			t.Fatal(e)
		}
		r.Body.Close()
		if r.StatusCode != 405 {
			t.Errorf("%s: %d", method, r.StatusCode)
		}
	}
	if hits != 0 {
		t.Fatal("write reached Calibre")
	}
	req, _ := http.NewRequest("GET", proxy.URL+"/get/book?id=1&id=2", nil)
	req.Header.Set("Authorization", "Basic fake")
	req.Header.Set("X-Forwarded-For", "spoof")
	r, e := http.DefaultClient.Do(req)
	if e != nil {
		t.Fatal(e)
	}
	defer r.Body.Close()
	b, _ := io.ReadAll(r.Body)
	if r.StatusCode != 200 || string(b) != "book-data" {
		t.Fatalf("download: %d %s", r.StatusCode, b)
	}
}
func TestProxyFailure(t *testing.T) {
	u, _ := url.Parse("http://127.0.0.1:1")
	r := httptest.NewRecorder()
	ReadOnlyProxy(u).ServeHTTP(r, httptest.NewRequest("GET", "http://books/", nil))
	if r.Code != 502 {
		t.Fatal(r.Code)
	}
}
func goodConfig(t *testing.T) Config {
	t.Helper()
	d := t.TempDir()
	os.WriteFile(filepath.Join(d, "metadata.db"), nil, 0600)
	b := filepath.Join(d, "server")
	os.WriteFile(b, []byte("#!/bin/sh\nexit 99\n"), 0700)
	return Config{d, b, "calibre-books", 18181, 8081}
}
func TestConfigValidation(t *testing.T) {
	c := goodConfig(t)
	if e := c.Validate(); e != nil {
		t.Fatal(e)
	}
	for _, h := range []string{"", "-bad", "bad-", "BAD", "a.b", strings.Repeat("a", 64)} {
		b := c
		b.Hostname = h
		if b.Validate() == nil {
			t.Error(h)
		}
	}
	b := c
	b.Library = "relative"
	if b.Validate() == nil {
		t.Error("relative path")
	}
	b = c
	b.RemotePort = 0
	if b.Validate() == nil {
		t.Error("invalid port")
	}
	p := filepath.Join(c.Library, "config.json")
	os.WriteFile(p, []byte(`{"unexpected":true}`), 0600)
	if _, e := LoadConfig(p); e == nil {
		t.Error("unknown field")
	}
}
func TestPrivateAtomicStatus(t *testing.T) {
	p := filepath.Join(t.TempDir(), "status.json")
	if e := AtomicJSON(p, Status{State: "NeedsLogin"}); e != nil {
		t.Fatal(e)
	}
	st, _ := os.Stat(p)
	if st.Mode().Perm() != 0600 {
		t.Fatal(st.Mode())
	}
	var s Status
	b, _ := os.ReadFile(p)
	if json.Unmarshal(b, &s) != nil || s.State != "NeedsLogin" {
		t.Fatal(string(b))
	}
}
func TestAuthURL(t *testing.T) {
	for _, s := range []string{"http://login.tailscale.com/a/1", "https://evil.example/", "https://login.tailscale.com.evil/a", "https://user@login.tailscale.com/a"} {
		if validAuthURL(s) {
			t.Error(s)
		}
	}
	if !validAuthURL("https://login.tailscale.com/a/123") {
		t.Error("valid URL rejected")
	}
}
func TestReadiness(t *testing.T) {
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/opds" {
			t.Error(r.URL.Path)
		}
	}))
	defer s.Close()
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	if e := waitReady(ctx, strings.TrimPrefix(s.URL, "http://"), make(chan error)); e != nil {
		t.Fatal(e)
	}
	cancel()
	if e := waitReady(ctx, "127.0.0.1:1", make(chan error)); e == nil {
		t.Error("cancellation ignored")
	}
}
func TestBusyPort(t *testing.T) {
	c := goodConfig(t)
	ln, e := net.Listen("tcp4", "127.0.0.1:0")
	if e != nil {
		t.Fatal(e)
	}
	defer ln.Close()
	c.LocalPort = ln.Addr().(*net.TCPAddr).Port
	AtomicJSON(filepath.Join(c.Library, "config.json"), c)
	e = Run(context.Background(), c.Library, "test")
	if e == nil || !strings.Contains(e.Error(), "busy") {
		t.Fatal(e)
	}
	var s Status
	b, _ := os.ReadFile(filepath.Join(c.Library, "status.json"))
	json.Unmarshal(b, &s)
	if s.State != "Error" {
		t.Fatal(string(b))
	}
}
