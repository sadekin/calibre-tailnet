package bridge

import (
	"context"
	_ "embed"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"tailscale.com/tsnet"
	"time"
)

//go:embed worker.py
var calibreWorker []byte

type stateStore struct {
	mu    sync.Mutex
	value Status
	path  string
}

func (s *stateStore) set(v Status) {
	s.mu.Lock()
	defer s.mu.Unlock()
	v.Updated = time.Now()
	s.value = v
	_ = AtomicJSON(s.path, v)
}
func (s *stateStore) get() Status { s.mu.Lock(); defer s.mu.Unlock(); return s.value }
func Run(ctx context.Context, dir, version string) (retErr error) {
	if e := os.MkdirAll(dir, 0700); e != nil {
		return e
	}
	if e := os.Chmod(dir, 0700); e != nil {
		return e
	}
	lock, e := os.OpenFile(filepath.Join(dir, "daemon.lock"), os.O_CREATE|os.O_RDWR, 0600)
	if e != nil {
		return e
	}
	defer lock.Close()
	if e = syscall.Flock(int(lock.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); e != nil {
		return fmt.Errorf("companion is already running")
	}
	defer syscall.Flock(int(lock.Fd()), syscall.LOCK_UN)
	state := &stateStore{path: filepath.Join(dir, "status.json")}
	state.set(Status{Version: version, State: "Starting"})
	defer func() {
		s := Status{Version: version, State: "Stopped"}
		if retErr != nil {
			s.State = "Error"
			s.Error = retErr.Error()
		}
		state.set(s)
	}()
	cfg, e := LoadConfig(filepath.Join(dir, "config.json"))
	if e != nil {
		return e
	}
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	addr := net.JoinHostPort("127.0.0.1", fmt.Sprint(cfg.LocalPort))
	probe, e := net.Listen("tcp4", addr)
	if e != nil {
		return fmt.Errorf("local Calibre port is busy: %w", e)
	}
	probe.Close()
	logFile, e := os.OpenFile(filepath.Join(dir, "calibre.log"), os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0600)
	if e != nil {
		return e
	}
	defer logFile.Close()
	workerPath := filepath.Join(dir, "worker.py")
	if err := os.WriteFile(workerPath, calibreWorker, 0600); err != nil {
		return err
	}
	debugPath := filepath.Join(filepath.Dir(cfg.CalibreServer), "calibre-debug")
	child := exec.Command(debugPath, "-e", workerPath, "--", dir)
	child.Env = append(os.Environ(), "CALIBRE_CONFIG_DIRECTORY="+filepath.Join(dir, "calibre-config"))
	child.Stdout = logFile
	child.Stderr = logFile
	child.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	if e = child.Start(); e != nil {
		return fmt.Errorf("start Calibre: %w", e)
	}
	done := make(chan error, 1)
	exited := make(chan struct{})
	var childErr error
	go func() { childErr = child.Wait(); close(exited); done <- childErr }()
	var stopOnce sync.Once
	stopChild := func() {
		stopOnce.Do(func() {
			_ = syscall.Kill(-child.Process.Pid, syscall.SIGTERM)
			select {
			case <-exited:
			case <-time.After(4 * time.Second):
				_ = syscall.Kill(-child.Process.Pid, syscall.SIGKILL)
				<-exited
			}
		})
	}
	defer stopChild()
	// Stop requests must also clean up a worker while tsnet is still starting.
	go func() {
		select {
		case <-ctx.Done():
			stopChild()
		case <-exited:
		}
	}()

	readyCtx, readyCancel := context.WithTimeout(ctx, 20*time.Second)
	defer readyCancel()
	if e = waitReady(readyCtx, addr, done); e != nil {
		return e
	}
	ts := &tsnet.Server{Dir: filepath.Join(dir, "node"), Hostname: cfg.Hostname, UserLogf: func(string, ...any) {}}
	defer ts.Close()
	lc, e := ts.LocalClient()
	if e != nil {
		return fmt.Errorf("start private network: %w", e)
	}
	control, e := listenControl(dir, state, lc)
	if e != nil {
		return e
	}
	defer control.Close()
	ln, e := ts.Listen("tcp", fmt.Sprintf(":%d", cfg.RemotePort))
	if e != nil {
		return e
	}
	defer ln.Close()
	target, _ := url.Parse("http://" + addr)
	server := &http.Server{Handler: ReadOnlyProxy(target), ReadHeaderTimeout: 10 * time.Second, IdleTimeout: 60 * time.Second, MaxHeaderBytes: 64 << 10}
	defer server.Close()
	defer stopChild() // child cleanup precedes potentially slow network teardown
	serverDone := make(chan error, 1)
	go func() { serverDone <- server.Serve(ln) }()
	update := func() {
		q, cancel := context.WithTimeout(ctx, 3*time.Second)
		defer cancel()
		st, e := lc.StatusWithoutPeers(q)
		if e != nil {
			state.set(Status{Version: version, State: "Connecting", Error: "Cannot read private network status"})
			return
		}
		s := Status{Version: version, State: st.BackendState, Health: st.Health}
		if st.BackendState == "Running" {
			if st.Self != nil && st.Self.DNSName != "" {
				s.URL = fmt.Sprintf("http://%s:%d/", strings.TrimSuffix(st.Self.DNSName, "."), cfg.RemotePort)
			}
			for _, ip := range st.TailscaleIPs {
				if ip.Is4() {
					s.IPURL = fmt.Sprintf("http://%s:%d/", ip, cfg.RemotePort)
					break
				}
			}
		} else if validAuthURL(st.AuthURL) {
			s.AuthURL = st.AuthURL
		}
		state.set(s)
	}
	update()
	ticker := time.NewTicker(2 * time.Second)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			// Network teardown can wait on relays. Stop the library process first,
			// while launchd still gives us time for graceful cleanup.
			stopChild()
			return nil
		case <-exited:
			return fmt.Errorf("Calibre stopped: %v", childErr)
		case e := <-serverDone:
			if !errors.Is(e, http.ErrServerClosed) {
				return e
			}
			return nil
		case <-ticker.C:
			update()
		}
	}
}
func waitReady(ctx context.Context, addr string, done <-chan error) error {
	ticker := time.NewTicker(200 * time.Millisecond)
	defer ticker.Stop()
	transport := &http.Transport{Proxy: nil}
	defer transport.CloseIdleConnections()
	client := &http.Client{Timeout: time.Second, Transport: transport}
	for {
		select {
		case <-ctx.Done():
			return fmt.Errorf("Calibre did not become ready: %w", ctx.Err())
		case e := <-done:
			return fmt.Errorf("Calibre exited during startup: %v", e)
		case <-ticker.C:
			req, _ := http.NewRequestWithContext(ctx, "GET", "http://"+addr+"/opds", nil)
			r, e := client.Do(req)
			if e == nil {
				io.Copy(io.Discard, io.LimitReader(r.Body, 1024))
				r.Body.Close()
				if r.StatusCode == 200 {
					return nil
				}
			}
		}
	}
}
func validAuthURL(raw string) bool {
	u, e := url.Parse(raw)
	return e == nil && u.Scheme == "https" && u.Host == "login.tailscale.com" && u.User == nil
}
