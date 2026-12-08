// #23 사진 크게 보기: 화면 가득(검은 배경) + 옆으로 넘기기 + 핀치줌
// - 두 손가락으로 벌리면 확대(최대 4배), 확대한 채로 한 손가락으로 끌어서 이동
// - 두 번 탭하면 2.5배 ↔ 원래대로
// - 확대 중에는 옆 사진으로 안 넘어간다 (끌기와 넘기기가 섞이지 않게)
// - 안드로이드 뒤로 가기는 Modal의 onRequestClose가 받아서 이 창만 닫는다 (확인 화면의 "버릴까요?"는 안 뜸)
// 새 라이브러리 없이 React Native 기본 PanResponder로 만들어서 Expo Go·APK 둘 다 그대로 된다
import { useEffect, useRef, useState } from 'react';
import { Animated, FlatList, Image, Modal, PanResponder, Pressable, Text, useWindowDimensions, View } from 'react-native';

const MAX_SCALE = 4;
const DOUBLE_TAP_SCALE = 2.5;
const DOUBLE_TAP_MS = 300;

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const distance = (t) => Math.hypot(t[0].pageX - t[1].pageX, t[0].pageY - t[1].pageY);

export default function PhotoViewer({ photos, index, onClose }) {
  const { width: W, height: H } = useWindowDimensions();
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
        <FlatList
          data={photos}
          horizontal
          pagingEnabled
          scrollEnabled={!zoomed}
          initialScrollIndex={index}
          getItemLayout={(_, i) => ({ length: W, offset: W * i, index: i })}
          keyExtractor={(p, i) => p.uri + i}
          onMomentumScrollEnd={(e) => setPage(Math.round(e.nativeEvent.contentOffset.x / W))}
          renderItem={({ item }) => <ZoomableImage uri={item.uri} W={W} H={H} onZoomChange={setZoomed} />}
        />

        {/* 위: 몇 번째 사진인지 + 닫기 */}
        <View style={{ position: 'absolute', top: 40, left: 16, right: 16, flexDirection: 'row', alignItems: 'center' }}>
          <Text style={{ color: '#fff', fontSize: 15, fontWeight: '700', flex: 1 }}>
            {photos.length > 1 ? `${page + 1} / ${photos.length}` : ''}
          </Text>
          <Pressable onPress={onClose} hitSlop={12} style={btn}>
            <Text style={btnText}>✕ 닫기</Text>
          </Pressable>
        </View>

        {/* 아래: 사용법 안내 */}
        <View pointerEvents="none" style={{ position: 'absolute', bottom: 36, left: 0, right: 0, alignItems: 'center' }}>
          <Text style={{ color: 'rgba(255,255,255,0.75)', fontSize: 13 }}>
            {zoomed ? '끌어서 이동 · 두 번 탭하면 원래대로' : '두 손가락으로 확대 · 두 번 탭해도 확대'}
          </Text>
        </View>
      </View>
    </Modal>
  );
}

// 사진 한 장. 확대·이동은 transform(scale, translate)으로 하고, 손을 떼면 지금 값을 저장해 둔다
function ZoomableImage({ uri, W, H, onZoomChange }) {
  const scale = useRef(new Animated.Value(1)).current;
  const tx = useRef(new Animated.Value(0)).current;
  const ty = useRef(new Animated.Value(0)).current;
  // 손을 뗐을 때의 값(scale, x, y)과 지금 하는 동작의 시작 값
  const st = useRef({ scale: 1, x: 0, y: 0, pinch: null, panFrom: null, lastTap: 0, cur: { s: 1, x: 0, y: 0 } }).current;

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
      // 탭(두 번 탭)도 받아야 해서 처음부터 잡는다
      onStartShouldSetPanResponder: () => true,
      onMoveShouldSetPanResponder: (e) => e.nativeEvent.touches.length === 2 || st.scale > 1,
      // 확대 안 했고 한 손가락이면, 옆으로 넘기기(FlatList)에 양보한다
      onPanResponderTerminationRequest: () => st.scale <= 1 && !st.pinch,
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
        }
      },
      onPanResponderRelease: (e, g) => {
        const wasPinch = !!st.pinch;
        st.pinch = null;
        st.panFrom = null;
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

const btn = { backgroundColor: 'rgba(255,255,255,0.18)', borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14 };
const btnText = { color: '#fff', fontSize: 15, fontWeight: '700' };
