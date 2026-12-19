package bridge

import (
	"net/http"
	"net/http/httputil"
	"net/url"
	"time"
)

func ReadOnlyProxy(target *url.URL) http.Handler {
	proxy := &httputil.ReverseProxy{
		Rewrite: func(r *httputil.ProxyRequest) {
			r.SetURL(target)
			r.Out.Host = target.Host
			for _, h := range []string{"Authorization", "Forwarded", "X-Forwarded-For", "X-Forwarded-Host"} {
				r.Out.Header.Del(h)
			}
		},
		Transport: &http.Transport{Proxy: nil, ResponseHeaderTimeout: 30 * time.Second, IdleConnTimeout: 90 * time.Second},
		ErrorHandler: func(w http.ResponseWriter, r *http.Request, e error) {
			http.Error(w, "Calibre is unavailable. Check Calibre Tailnet on your Mac.", http.StatusBadGateway)
		},
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != "GET" && r.Method != "HEAD" && r.Method != "OPTIONS" {
			w.Header().Set("Allow", "GET, HEAD, OPTIONS")
			http.Error(w, "This library is read-only", http.StatusMethodNotAllowed)
			return
		}
		proxy.ServeHTTP(w, r)
	})
}
