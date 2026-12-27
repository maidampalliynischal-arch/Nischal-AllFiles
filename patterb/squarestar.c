#include <stdio.h>
void square(int rows, int i, int j){
    for(i = 0;i < rows ;i++){
        for(j = 0;j < rows;j++){
            printf(" * ");
        }
        printf("\n");
    }
}
int main(){
    int rows = 4;
    int i;
    int j;
     square(4, 0, 0);
    return 0;
}