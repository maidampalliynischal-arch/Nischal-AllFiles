#include <stdio.h>
void perimeter(int rows){
    for(int i = 0;i < rows;i++){
        for(int j = 0;j < rows;j++){
            if(i == 0 || i == rows - 1 || j == 0 || j == rows - 1){
                printf("* ");
            }
            else{
                printf("  ");
            }
        }
        printf("\n");
    }
}
int main(){
    int rows = 4;
    perimeter(rows);
    return 0;
}