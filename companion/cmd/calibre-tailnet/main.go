package main

import (
	"context"
	"flag"
	"fmt"
	"github.com/sadekin/calibre-tailnet/companion/internal/bridge"
	"os"
	"os/signal"
	"path/filepath"
	"syscall"
)

var version = "0.1.0-dev"

func main() {
	if e := run(); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
func run() error {
	fs := flag.NewFlagSet("calibre-tailnet", flag.ContinueOnError)
	dir := fs.String("data-dir", "", "private application data directory")
	if len(os.Args) < 2 {
		return fmt.Errorf("usage: calibre-tailnet <run|status|login|logout|version> [--data-dir PATH]")
	}
	action := os.Args[1]
	if action == "version" {
		fmt.Println(version)
		return nil
	}
	if e := fs.Parse(os.Args[2:]); e != nil {
		return e
	}
	if *dir == "" || !filepath.IsAbs(*dir) {
		return fmt.Errorf("--data-dir must be an absolute path")
	}
	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()
	switch action {
	case "run":
		return bridge.Run(ctx, *dir, version)
	case "status":
		b, e := os.ReadFile(filepath.Join(*dir, "status.json"))
		if e != nil {
			return e
		}
		fmt.Println(string(b))
		return nil
	case "login", "logout":
		return bridge.Command(ctx, *dir, action)
	default:
		return fmt.Errorf("unknown command: %s", action)
	}
}
