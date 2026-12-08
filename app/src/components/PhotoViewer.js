// #23 사진 크게 보기: 화면 가득(검은 배경) + 옆으로 넘기기 + 핀치줌
// - 두 손가락으로 벌리면 확대(최대 4배), 확대한 채로 한 손가락으로 끌어서 이동
// - 두 번 탭하면 2.5배 ↔ 원래대로
// - 확대 안 했을 때 한 손가락으로 옆으로 밀면 다음·이전 사진, 확대 중에는 끌기만 (섞이지 않게)
// - 옆으로 넘기기를 FlatList(가로 스크롤)로 하면 안드로이드에서 손가락이 조금만 움직여도 스크롤이 터치를 가져가서
//   핀치가 중간에 끊긴다 (폰 확인 때 두 번 탭은 되고 핀치는 안 됨). 그래서 넘기기도 같은 PanResponder에서 직접 처리한다
// - 안드로이드 뒤로 가기는 Modal의 onRequestClose가 받아서 이 창만 닫는다 (확인 화면의 "버릴까요?"는 안 뜸)
// 새 라이브러리 없이 React Native 기본 PanResponder로 만들어서 Expo Go·APK 둘 다 그대로 된다
import { useEffect, useRef, useState } from 'react';
import { Animated, Image, Modal, PanResponder, Pressable, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

const MAX_SCALE = 4;
const DOUBLE_TAP_SCALE = 2.5;
const DOUBLE_TAP_MS = 300;
const SWIPE_PX = 60; // 이만큼 옆으로 밀면 다음·이전 사진

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const distance = (t) => Math.hypot(t[0].pageX - t[1].pageX, t[0].pageY - t[1].pageY);

export default function PhotoViewer({ photos, index, onClose }) {
  const { width: W, height: H } = useWindowDimensions();
  const insets = useSafeAreaInsets(); // 상태 표시줄·아래 버튼 줄에 글자가 가리지 않게
  const [page, setPage] = useState(index ?? 0);
  const [zoomed, setZoomed] = useState(false);
  const visible = index != null && photos.length > 0;

  useEffect(() => {
    if (visible) {
      setPage(index);
      setZoomed(false);
    }
  }, [visible, index]);

  if (!visible) return null;

  return (
    <Modal visible animationType="fade" onRequestClose={onClose} statusBarTranslucent>
      <View style={{ flex: 1, backgroundColor: '#000' }}>
        <ZoomableImage
          key={page} // 사진이 바뀌면 확대 상태도 처음부터
          uri={photos[Math.min(page, photos.length - 1)].uri}
          W={W}
          H={H}
          onZoomChange={setZoomed}
          onSwipe={(dir) => setPage((p) => Math.min(photos.length - 1, Math.max(0, p + dir)))}
        />

        {/* 위: 몇 번째 사진인지 + 닫기. 어두운 띠를 깔아서 확대한 사진 글자와 겹쳐도 읽히게 */}
        <View
          style={{ position: 'absolute', top: 0, left: 0, right: 0, paddingTop: insets.top + 8, paddingBottom: 10,
            paddingHorizontal: 16, flexDirection: 'row', alignItems: 'center', backgroundColor: 'rgba(0,0,0,0.6)' }}
        >
          <Text style={{ color: '#fff', fontSize: 15, fontWeight: '700', flex: 1 }}>
            {photos.length > 1 ? `${page + 1} / ${photos.length}` : ''}
          </Text>
          <Pressable onPress={onClose} hitSlop={12} style={btn}>
            <Text style={btnText}>✕ 닫기</Text>
          </Pressable>
        </View>

        {/* 아래: 사용법 안내 */}
        <View
          pointerEvents="none"
          style={{ position: 'absolute', bottom: 0, left: 0, right: 0, alignItems: 'center',
            paddingTop: 10, paddingBottom: insets.bottom + 14, backgroundColor: 'rgba(0,0,0,0.6)' }}
        >
          <Text style={{ color: '#fff', fontSize: 14 }}>
            {zoomed
              ? '끌어서 이동 · 두 번 탭하면 원래대로'
              : `두 손가락으로 확대 · 두 번 탭해도 확대${photos.length > 1 ? ' · 옆으로 밀어 넘기기' : ''}`}
          </Text>
        </View>
      </View>
    </Modal>
  );
}

// 사진 한 장. 확대·이동은 transform(scale, translate)으로 하고, 손을 떼면 지금 값을 저장해 둔다
function ZoomableImage({ uri, W, H, onZoomChange, onSwipe }) {
  const scale = useRef(new Animated.Value(1)).current;
  const tx = useRef(new Animated.Value(0)).current;
  const ty = useRef(new Animated.Value(0)).current;
  // 손을 뗐을 때의 값(scale, x, y)과 지금 하는 동작의 시작 값
  const st = useRef({ scale: 1, x: 0, y: 0, pinch: null, panFrom: null, lastTap: 0, cur: { s: 1, x: 0, y: 0 } }).current;
  const swipeRef = useRef(onSwipe);
  swipeRef.current = onSwipe;

  useEffect(() => onZoomChange(false), []); // 새 사진은 확대 안 한 상태

  // 확대한 만큼만 끌 수 있게 (사진 밖 검은 곳으로 끝없이 안 나가게)
  const limit = (s, x, y) => {
    const mx = (W * (s - 1)) / 2;
    const my = (H * (s - 1)) / 2;
    return [clamp(x, -mx, mx), clamp(y, -my, my)];
  };

  const apply = (s, x, y) => {
    st.cur = { s, x, y };
    scale.setValue(s);
    tx.setValue(x);
    ty.setValue(y);
  };

  const settle = (s, x, y, animate) => {
    if (s < 1.05) [s, x, y] = [1, 0, 0]; // 거의 원래 크기면 딱 원래대로
    [x, y] = limit(s, x, y);
    Object.assign(st, { scale: s, x, y });
    st.cur = { s, x, y };
    if (animate) {
      Animated.parallel([
        Animated.timing(scale, { toValue: s, duration: 180, useNativeDriver: true }),
        Animated.timing(tx, { toValue: x, duration: 180, useNativeDriver: true }),
        Animated.timing(ty, { toValue: y, duration: 180, useNativeDriver: true }),
      ]).start();
    } else {
      apply(s, x, y);
    }
    onZoomChange(s > 1);
  };

  const responder = useRef(
    PanResponder.create({
      // 탭·두 번 탭·넘기기·핀치를 모두 여기서 처리하니까 처음부터 잡고 놓지 않는다
      onStartShouldSetPanResponder: () => true,
      onMoveShouldSetPanResponder: () => true,
      onPanResponderTerminationRequest: () => false,
      onPanResponderGrant: () => {
        st.pinch = null;
        st.panFrom = null;
      },
      onPanResponderMove: (e, g) => {
        const touches = e.nativeEvent.touches;
        if (touches.length === 2) {
          const d = distance(touches);
          if (!st.pinch) st.pinch = { d, s: st.cur.s };
          const s = clamp((st.pinch.s * d) / st.pinch.d, 1, MAX_SCALE);
          const [x, y] = limit(s, st.cur.x, st.cur.y);
          apply(s, x, y);
          st.panFrom = null; // 두 손가락 → 한 손가락으로 바뀌면 거기서부터 다시 끌기
          return;
        }
        if (touches.length === 1 && st.cur.s > 1) {
          if (!st.panFrom) st.panFrom = { x: st.cur.x - g.dx, y: st.cur.y - g.dy };
          const [x, y] = limit(st.cur.s, st.panFrom.x + g.dx, st.panFrom.y + g.dy);
          apply(st.cur.s, x, y);
        } else if (touches.length === 1 && !st.pinch) {
          tx.setValue(g.dx); // 확대 안 했을 때: 넘기는 느낌만 (손 떼면 제자리 또는 다음 사진)
        }
      },
      onPanResponderRelease: (e, g) => {
        const wasPinch = !!st.pinch;
        st.pinch = null;
        st.panFrom = null;
        if (!wasPinch && st.scale <= 1 && Math.abs(g.dx) > SWIPE_PX && Math.abs(g.dx) > Math.abs(g.dy)) {
          tx.setValue(0);
          return swipeRef.current(g.dx < 0 ? 1 : -1); // 왼쪽으로 밀면 다음 사진
        }
        const isTap = !wasPinch && Math.abs(g.dx) < 10 && Math.abs(g.dy) < 10;
        if (isTap) {
          const now = Date.now();
          if (now - st.lastTap < DOUBLE_TAP_MS) {
            st.lastTap = 0;
            return st.scale > 1 ? settle(1, 0, 0, true) : settle(DOUBLE_TAP_SCALE, 0, 0, true);
          }
          st.lastTap = now;
        }
        settle(st.cur.s, st.cur.x, st.cur.y, false);
      },
      onPanResponderTerminate: () => {
        st.pinch = null;
        st.panFrom = null;
        settle(st.cur.s, st.cur.x, st.cur.y, false);
      },
    })
  ).current;

  return (
    <View style={{ width: W, height: H, overflow: 'hidden' }} {...responder.panHandlers}>
      <Animated.View style={{ flex: 1, transform: [{ translateX: tx }, { translateY: ty }, { scale }] }}>
        <Image source={{ uri }} style={{ width: W, height: H }} resizeMode="contain" />
      </Animated.View>
    </View>
  );
}

const btn = { backgroundColor: 'rgba(255,255,255,0.22)', borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14 };
const btnText = { color: '#fff', fontSize: 15, fontWeight: '700' };
