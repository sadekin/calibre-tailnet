package bridge

import (
	"context"
	"encoding/json"
	"fmt"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"tailscale.com/client/local"
	"time"
)

func listenControl(dir string, state *stateStore, lc *local.Client) (*http.Server, error) {
	socket := filepath.Join(dir, "control.sock")
	if e := os.Remove(socket); e != nil && !os.IsNotExist(e) {
		return nil, e
	}
	ln, e := net.Listen("unix", socket)
	if e != nil {
		return nil, e
	}
	if e = os.Chmod(socket, 0600); e != nil {
		ln.Close()
		return nil, e
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /status", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(state.get())
	})
	for _, action := range []string{"login", "logout"} {
		mux.HandleFunc("POST /"+action, func(w http.ResponseWriter, r *http.Request) {
			ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
			defer cancel()
			var e error
			if action == "login" {
				e = lc.StartLoginInteractive(ctx)
			} else {
				e = lc.Logout(ctx)
			}
			if e != nil {
				http.Error(w, "Account operation failed", 502)
				return
			}
			w.WriteHeader(204)
		})
	}
	server := &http.Server{Handler: mux, ReadHeaderTimeout: 3 * time.Second, IdleTimeout: 5 * time.Second}
	go server.Serve(ln)
	return server, nil
}
func Command(ctx context.Context, dir, action string) error {
	if action != "login" && action != "logout" {
		return fmt.Errorf("unknown account command")
	}
	tr := &http.Transport{DialContext: func(ctx context.Context, _, _ string) (net.Conn, error) {
		return (&net.Dialer{}).DialContext(ctx, "unix", filepath.Join(dir, "control.sock"))
	}}
	defer tr.CloseIdleConnections()
	req, _ := http.NewRequestWithContext(ctx, "POST", "http://local/"+action, nil)
	r, e := (&http.Client{Transport: tr, Timeout: 7 * time.Second}).Do(req)
	if e != nil {
		return e
	}
	defer r.Body.Close()
	if r.StatusCode != 204 {
		return fmt.Errorf("account command failed (%d)", r.StatusCode)
	}
	return nil
}
