package bridge

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"time"
)

type Config struct {
	Library       string `json:"library"`
	CalibreServer string `json:"calibre_server"`
	Hostname      string `json:"hostname"`
	LocalPort     int    `json:"local_port"`
	RemotePort    int    `json:"remote_port"`
}
type Status struct {
	Version string    `json:"version"`
	State   string    `json:"state"`
	AuthURL string    `json:"auth_url,omitempty"`
	URL     string    `json:"url,omitempty"`
	IPURL   string    `json:"ip_url,omitempty"`
	Error   string    `json:"error,omitempty"`
	Health  []string  `json:"health,omitempty"`
	Updated time.Time `json:"updated"`
}

var hostnameRE = regexp.MustCompile(`^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$`)

func LoadConfig(path string) (Config, error) {
	var c Config
	f, e := os.Open(path)
	if e != nil {
		return c, e
	}
	defer f.Close()
	dec := json.NewDecoder(f)
	dec.DisallowUnknownFields()
	if e = dec.Decode(&c); e != nil {
		return c, e
	}
	return c, c.Validate()
}
func (c Config) Validate() error {
	if !hostnameRE.MatchString(c.Hostname) {
		return fmt.Errorf("hostname must contain 1–63 lowercase letters, digits or internal hyphens")
	}
	for _, p := range []int{c.LocalPort, c.RemotePort} {
		if p < 1024 || p > 65535 {
			return fmt.Errorf("ports must be between 1024 and 65535")
		}
	}
	if !filepath.IsAbs(c.Library) || !filepath.IsAbs(c.CalibreServer) {
		return fmt.Errorf("library and calibre-server paths must be absolute")
	}
	db, e := os.Stat(filepath.Join(c.Library, "metadata.db"))
	if e != nil || !db.Mode().IsRegular() {
		return fmt.Errorf("selected folder is not a Calibre library (metadata.db missing)")
	}
	bin, e := os.Stat(c.CalibreServer)
	if e != nil || !bin.Mode().IsRegular() || bin.Mode()&0111 == 0 {
		return fmt.Errorf("calibre-server executable is missing or not executable")
	}
	return nil
}
func AtomicJSON(path string, v any) error {
	data, e := json.MarshalIndent(v, "", "  ")
	if e != nil {
		return e
	}
	f, e := os.CreateTemp(filepath.Dir(path), ".status-*")
	if e != nil {
		return e
	}
	defer os.Remove(f.Name())
	if e = f.Chmod(0600); e != nil {
		f.Close()
		return e
	}
	if _, e = f.Write(data); e != nil {
		f.Close()
		return e
	}
	if e = f.Close(); e != nil {
		return e
	}
	return os.Rename(f.Name(), path)
}
