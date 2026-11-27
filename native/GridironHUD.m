#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>

@interface AppDelegate : NSObject <NSApplicationDelegate, NSWindowDelegate, WKScriptMessageHandler, WKNavigationDelegate>
@property (strong) NSWindow *window;
@property (strong) WKWebView *webView;
@property (strong) NSString *currentDock;
- (void)setWindowMode:(NSString *)mode dockPos:(NSString *)dockPos animate:(BOOL)animate;
@end

static NSString *gInitialURL = @"http://127.0.0.1:8766";

@implementation AppDelegate

- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    self.currentDock = @"bottom";

    NSScreen *screen = [NSScreen mainScreen];
    NSRect sf = screen.visibleFrame;
    CGFloat w = 920.0;
    CGFloat h = 540.0;
    CGFloat x = sf.origin.x + (sf.size.width - w) / 2.0;
    CGFloat y = sf.origin.y + (sf.size.height - h) / 2.0;
    NSRect frame = NSMakeRect(x, y, w, h);

    self.window = [[NSWindow alloc] initWithContentRect:frame
                                              styleMask:(NSWindowStyleMaskTitled |
                                                         NSWindowStyleMaskClosable |
                                                         NSWindowStyleMaskMiniaturizable |
                                                         NSWindowStyleMaskResizable |
                                                         NSWindowStyleMaskFullSizeContentView)
                                                backing:NSBackingStoreBuffered
                                                  defer:NO];

    [self.window setTitle:@"Gridiron Live - Football Screen Ticker Overlay"];
    self.window.titleVisibility = NSWindowTitleHidden;
    self.window.titlebarAppearsTransparent = YES;
    self.window.opaque = NO;
    self.window.backgroundColor = [NSColor colorWithCalibratedRed:9.0/255.0 green:13.0/255.0 blue:22.0/255.0 alpha:0.98];
    self.window.hasShadow = YES;
    self.window.movableByWindowBackground = YES;
    self.window.delegate = self;

    // CRITICAL: Persist across all spaces and float on top of full-screen applications!
    self.window.collectionBehavior = (NSWindowCollectionBehaviorCanJoinAllSpaces |
                                      NSWindowCollectionBehaviorFullScreenAuxiliary |
                                      NSWindowCollectionBehaviorMoveToActiveSpace);
    self.window.level = NSFloatingWindowLevel;

    // WebKit Configuration
    WKWebViewConfiguration *config = [[WKWebViewConfiguration alloc] init];
    WKUserContentController *ucc = [[WKUserContentController alloc] init];
    [ucc addScriptMessageHandler:self name:@"gridiron"];
    config.userContentController = ucc;

    self.webView = [[WKWebView alloc] initWithFrame:self.window.contentView.bounds configuration:config];
    self.webView.autoresizingMask = NSViewWidthSizable | NSViewHeightSizable;
    self.webView.navigationDelegate = self;
    [self.webView setValue:@NO forKey:@"drawsBackground"];
    [self.window.contentView addSubview:self.webView];

    // Load Gridiron web app
    NSURL *url = [NSURL URLWithString:gInitialURL];
    NSLog(@"GridironHUD loading: %@", url);
    [self.webView loadRequest:[NSURLRequest requestWithURL:url]];

    [self.window makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];
}

- (void)webView:(WKWebView *)webView didFailNavigation:(WKNavigation *)navigation withError:(NSError *)error {
    NSLog(@"WKWebView didFailNavigation: %@", error);
}

- (void)webView:(WKWebView *)webView didFailProvisionalNavigation:(WKNavigation *)navigation withError:(NSError *)error {
    NSLog(@"WKWebView didFailProvisionalNavigation: %@", error);
}

- (void)webView:(WKWebView *)webView didFinishNavigation:(WKNavigation *)navigation {
    NSLog(@"WKWebView loaded successfully!");
}

- (void)userContentController:(WKUserContentController *)userContentController didReceiveScriptMessage:(WKScriptMessage *)message {
    if (![message.body isKindOfClass:[NSDictionary class]]) return;
    NSDictionary *dict = (NSDictionary *)message.body;
    NSString *action = dict[@"action"];

    dispatch_async(dispatch_get_main_queue(), ^{
        if ([action isEqualToString:@"mode"]) {
            [self setWindowMode:dict[@"mode"] dockPos:nil animate:YES];
        } else if ([action isEqualToString:@"dock"]) {
            [self setWindowMode:@"ticker" dockPos:dict[@"pos"] animate:YES];
        } else if ([action isEqualToString:@"close"]) {
            [NSApp terminate:nil];
        }
    });
}

- (void)setWindowMode:(NSString *)mode dockPos:(NSString *)dockPos animate:(BOOL)animate {
    if (dockPos) self.currentDock = dockPos;
    NSScreen *screen = self.window.screen ?: [NSScreen mainScreen];
    NSRect sf = screen.visibleFrame;

    CGFloat w, h, x, y;
    if ([mode isEqualToString:@"picker"]) {
        w = 920.0;
        h = 540.0;
        x = sf.origin.x + (sf.size.width - w) / 2.0;
        y = sf.origin.y + (sf.size.height - h) / 2.0;
    } else { // ticker
        w = 960.0;
        h = 230.0;
        x = sf.origin.x + (sf.size.width - w) / 2.0;
        if ([self.currentDock isEqualToString:@"top"]) {
            y = sf.origin.y + sf.size.height - h - 10.0;
        } else {
            y = sf.origin.y + 10.0;
        }
    }
    NSRect newFrame = NSMakeRect(x, y, w, h);
    [self.window setFrame:newFrame display:YES animate:animate];
}

- (void)windowWillClose:(NSNotification *)notification {
    [NSApp terminate:nil];
}

- (void)applicationWillTerminate:(NSNotification *)notification {
    // Notify local backend to exit cleanly
    NSURL *url = [NSURL URLWithString:@"http://127.0.0.1:8765/api/close"];
    NSURLRequest *req = [NSURLRequest requestWithURL:url cachePolicy:NSURLRequestUseProtocolCachePolicy timeoutInterval:1.0];
    [[[NSURLSession sharedSession] dataTaskWithRequest:req] resume];
}

@end

int main(int argc, const char * argv[]) {
    @autoreleasepool {
        if (argc > 1) {
            gInitialURL = [NSString stringWithUTF8String:argv[1]];
        }
        NSApplication *app = [NSApplication sharedApplication];
        [app setActivationPolicy:NSApplicationActivationPolicyRegular];
        AppDelegate *delegate = [[AppDelegate alloc] init];
        app.delegate = delegate;
        [app run];
    }
    return 0;
}
